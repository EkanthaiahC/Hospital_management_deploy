import io
import uuid
import json
import os
import logging
import urllib.request
import razorpay
from django.core import signing
from django.middleware.csrf import get_token
from django.utils.html import format_html
from datetime import datetime, timedelta, date

from django.shortcuts import render, redirect, reverse, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User, Group
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.db.models import Sum, Q
from django.http import HttpResponseRedirect, HttpResponse, request
from django.core.mail import send_mail
from django.conf import settings
from django.template.loader import get_template
from django.utils.crypto import get_random_string
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from xhtml2pdf import pisa

from . import forms, models

# ---------------------------------------------------------------------------------
# ------------------------ HOME & CLICK VIEWS -------------------------------------
# ---------------------------------------------------------------------------------

def home_view(request):
    if request.user.is_authenticated:
        return HttpResponseRedirect('afterlogin')
    return render(request, 'hospital/index.html')

def adminclick_view(request):
    if request.user.is_authenticated:
        return HttpResponseRedirect('afterlogin')
    return render(request, 'hospital/adminclick.html')

def doctorclick_view(request):
    if request.user.is_authenticated:
        return HttpResponseRedirect('afterlogin')
    return render(request, 'hospital/doctorclick.html')

def patientclick_view(request):
    if request.user.is_authenticated:
        return HttpResponseRedirect('afterlogin')
    return render(request, 'hospital/patientclick.html')


# ---------------------------------------------------------------------------------
# ------------------------ SIGNUP VIEWS -------------------------------------------
# ---------------------------------------------------------------------------------

def admin_signup_view(request):
    if request.user.is_authenticated:
        return redirect('afterlogin')
    form = forms.AdminSigupForm()
    if request.method == 'POST':
        form = forms.AdminSigupForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.set_password(form.cleaned_data['password'])
            user.is_active = False  # cannot log in until approved
            user.save()
            try:
                send_approval_email(user)
            except Exception as e:
                print("APPROVAL EMAIL FAILED:", e)
                user.delete()
                messages.error(request, "Could not send the request. Try again later.")
                return redirect('adminlogin')
            messages.success(request, "Request sent. You can log in after approval.")
            return redirect('adminlogin')
        else:
            print("FORM ERRORS:", form.errors)
    return render(request, 'hospital/adminsignup.html', {'form': form})

def send_approval_email(user):
    token = signing.TimestampSigner(salt='admin-approval').sign(str(user.pk))
    link = 'https://hospital-management-deploy-rjqp.onrender.com/approve-admin/' + token
    owner = os.environ['APPROVER_EMAIL']
    data = {
        'sender': {'email': owner},
        'to': [{'email': owner}],
        'subject': 'Admin access request',
        'textContent': f'{user.first_name} ({user.username}) wants admin access.\n'
                       f'Approve or reject within 24 hours:\n{link}',
    }
    req = urllib.request.Request(
        'https://api.brevo.com/v3/smtp/email',
        data=json.dumps(data).encode(),
        headers={'api-key': os.environ['BREVO_API_KEY'], 'Content-Type': 'application/json'},
    )
    urllib.request.urlopen(req, timeout=10)
    
def approve_admin_view(request, token):
    try:
        pk = signing.TimestampSigner(salt='admin-approval').unsign(token, max_age=86400)
        user = User.objects.get(pk=pk, is_active=False)
    except (signing.BadSignature, User.DoesNotExist):
        return HttpResponse('Link is invalid, expired or already used.', status=400)

    if request.method == 'POST':
        if request.POST.get('action') == 'approve':
            user.is_active = True
            user.save()
            group, _ = Group.objects.get_or_create(name='ADMIN')
            group.user_set.add(user)
            return HttpResponse('Approved.')
        user.delete()
        return HttpResponse('Rejected.')

    return HttpResponse(format_html(
        '<p>Admin request from <b>{}</b></p><form method="post">'
        '<input type="hidden" name="csrfmiddlewaretoken" value="{}">'
        '<button name="action" value="approve">Approve</button> '
        '<button name="action" value="reject">Reject</button></form>',
        user.username, get_token(request)))


def doctor_signup_view(request):
    if request.user.is_authenticated:
        return redirect('afterlogin')
    userForm = forms.DoctorUserForm()
    doctorForm = forms.DoctorForm()
    if request.method == 'POST':
        userForm = forms.DoctorUserForm(request.POST)
        doctorForm = forms.DoctorForm(request.POST, request.FILES)
        if userForm.is_valid() and doctorForm.is_valid():
            user = userForm.save(commit=False)
            user.set_password(userForm.cleaned_data['password'])
            user.save()
            doctor = doctorForm.save(commit=False)
            doctor.user = user
            doctor.save()
            my_doctor_group, created = Group.objects.get_or_create(name='DOCTOR')
            my_doctor_group.user_set.add(user)
            messages.success(request, "Doctor account created! Please wait for admin approval.")
            return redirect('doctorlogin')
        else:
            print("USER FORM ERRORS:", userForm.errors)
            print("DOCTOR FORM ERRORS:", doctorForm.errors)
    return render(request, 'hospital/doctorsignup.html', {
        'userForm': userForm,
        'doctorForm': doctorForm
    })


def patient_signup_view(request):
    if request.user.is_authenticated:
        return redirect('afterlogin')
    userForm = forms.PatientUserForm()
    patientForm = forms.PatientForm()
    if request.method == 'POST':
        userForm = forms.PatientUserForm(request.POST)
        patientForm = forms.PatientForm(request.POST, request.FILES)
        if userForm.is_valid() and patientForm.is_valid():
            user = userForm.save(commit=False)
            user.set_password(userForm.cleaned_data['password'])
            user.save()
            patient = patientForm.save(commit=False)
            patient.user = user
            patient.assignedDoctorId = patientForm.cleaned_data['assignedDoctorId'].user_id
            patient.save()
            my_patient_group, created = Group.objects.get_or_create(name='PATIENT')
            my_patient_group.user_set.add(user)
            messages.success(request, "Patient account created! Please wait for admin approval.")
            return redirect('patientlogin')
        else:
            print("USER FORM ERRORS:", userForm.errors)
            print("PATIENT FORM ERRORS:", patientForm.errors)
    return render(request, 'hospital/patientsignup.html', {
        'userForm': userForm,
        'patientForm': patientForm
    })


# ---------------------------------------------------------------------------------
# ------------------------ LOGIN VIEWS --------------------------------------------
# ---------------------------------------------------------------------------------

def adminlogin_view(request):
    if request.user.is_authenticated:
        return redirect('afterlogin')
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('afterlogin')
        else:
            messages.error(request, 'Invalid username or password. Please try again.')
    return render(request, 'hospital/adminlogin.html')


def doctorlogin_view(request):
    if request.user.is_authenticated:
        return redirect('afterlogin')
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('afterlogin')
        else:
            messages.error(request, 'Invalid username or password. Please try again.')
    return render(request, 'hospital/doctorlogin.html')


def patientlogin_view(request):
    if request.user.is_authenticated:
        return redirect('afterlogin')
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('afterlogin')
        else:
            messages.error(request, 'Invalid username or password. Please try again.')
    return render(request, 'hospital/patientlogin.html')


# ---------------------------------------------------------------------------------
# ------------------------ LOGOUT VIEW --------------------------------------------
# ---------------------------------------------------------------------------------

def logout_view(request):
    logout(request)
    return redirect('home')


# ---------------------------------------------------------------------------------
# ------------------------ ROLE CHECK HELPERS -------------------------------------
# ---------------------------------------------------------------------------------

def is_admin(user):
    return user.groups.filter(name='ADMIN').exists()

def is_doctor(user):
    return user.groups.filter(name='DOCTOR').exists()

def is_patient(user):
    return user.groups.filter(name='PATIENT').exists()


# ---------------------------------------------------------------------------------
# ------------------------ AFTER LOGIN REDIRECT -----------------------------------
# ---------------------------------------------------------------------------------

def afterlogin_view(request):
    if is_admin(request.user):
        return redirect('admin-dashboard')
    elif is_doctor(request.user):
        accountapproval = models.Doctor.objects.filter(user_id=request.user.id, status=True)
        if accountapproval:
            return redirect('doctor-dashboard')
        else:
            return render(request, 'hospital/doctor_wait_for_approval.html')
    elif is_patient(request.user):
        accountapproval = models.Patient.objects.filter(user_id=request.user.id, status=True)
        if accountapproval:
            return redirect('patient-dashboard')
        else:
            return render(request, 'hospital/patient_wait_for_approval.html')
    else:
        # User exists but belongs to no group
        messages.error(request, 'Your account is not assigned to any role. Please contact admin.')
        logout(request)
        return redirect('home')


# ---------------------------------------------------------------------------------
# ------------------------ ADMIN RELATED VIEWS ------------------------------------
# ---------------------------------------------------------------------------------

@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_dashboard_view(request):
    doctors = models.Doctor.objects.all().order_by('-id')
    patients = models.Patient.objects.all().order_by('-id')
    doctorcount = models.Doctor.objects.filter(status=True).count()
    pendingdoctorcount = models.Doctor.objects.filter(status=False).count()
    patientcount = models.Patient.objects.filter(status=True).count()
    pendingpatientcount = models.Patient.objects.filter(status=False).count()
    appointmentcount = models.Appointment.objects.filter(status=True).count()
    pendingappointmentcount = models.Appointment.objects.filter(status=False).count()
    mydict = {
        'doctors': doctors,
        'patients': patients,
        'doctorcount': doctorcount,
        'pendingdoctorcount': pendingdoctorcount,
        'patientcount': patientcount,
        'pendingpatientcount': pendingpatientcount,
        'appointmentcount': appointmentcount,
        'pendingappointmentcount': pendingappointmentcount,
        'billed': sum(models.PatientDischargeDetails.objects.values_list('total', flat=True)),
    }
    return render(request, 'hospital/admin_dashboard.html', context=mydict)


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_doctor_view(request):
    return render(request, 'hospital/admin_doctor.html')


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_view_doctor_view(request):
    doctors = models.Doctor.objects.filter(status=True)
    return render(request, 'hospital/admin_view_doctor.html', {'doctors': doctors})


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def delete_doctor_from_hospital_view(request, pk):
    doctor = models.Doctor.objects.get(id=pk)
    user = models.User.objects.get(id=doctor.user_id)
    user.delete()
    doctor.delete()
    return redirect('admin-view-doctor')


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def update_doctor_view(request, pk):
    doctor = models.Doctor.objects.get(id=pk)
    user = models.User.objects.get(id=doctor.user_id)
    userForm = forms.AdminUserForm(instance=user)
    doctorForm = forms.DoctorForm(instance=doctor)
    if request.method == 'POST':
        userForm = forms.AdminUserForm(request.POST, instance=user)
        doctorForm = forms.DoctorForm(request.POST, request.FILES, instance=doctor)
        if userForm.is_valid() and doctorForm.is_valid():
            userForm.save()
            doctor = doctorForm.save(commit=False)
            doctor.status = True
            doctor.save()
            return redirect('admin-view-doctor')
        print(userForm.errors, doctorForm.errors)
    mydict = {'userForm': userForm, 'doctorForm': doctorForm}
    return render(request, 'hospital/admin_update_doctor.html', context=mydict)


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_add_doctor_view(request):
    userForm = forms.AdminUserForm()
    doctorForm = forms.DoctorForm()
    if request.method == 'POST':
        userForm = forms.AdminUserForm(request.POST)
        doctorForm = forms.DoctorForm(request.POST, request.FILES)
        if userForm.is_valid() and doctorForm.is_valid():
            user = userForm.save(commit=False)
            user.username = 'doctor_' + uuid.uuid4().hex[:8]
            user.set_unusable_password()
            user.save()
            doctor = doctorForm.save(commit=False)
            doctor.user = user
            doctor.status = True
            doctor.save()
            group, created = Group.objects.get_or_create(name='DOCTOR')
            group.user_set.add(user)
            return redirect('admin-view-doctor')
        print(userForm.errors, doctorForm.errors)
    mydict = {'userForm': userForm, 'doctorForm': doctorForm}
    return render(request, 'hospital/admin_add_doctor.html', context=mydict)


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_approve_doctor_view(request):
    doctors = models.Doctor.objects.filter(status=False)
    return render(request, 'hospital/admin_approve_doctor.html', {'doctors': doctors})


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def approve_doctor_view(request, pk):
    doctor = models.Doctor.objects.get(id=pk)
    doctor.status = True
    doctor.save()
    return redirect(reverse('admin-approve-doctor'))


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def reject_doctor_view(request, pk):
    doctor = models.Doctor.objects.get(id=pk)
    user = models.User.objects.get(id=doctor.user_id)
    user.delete()
    doctor.delete()
    return redirect('admin-approve-doctor')


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_view_doctor_specialisation_view(request):
    doctors = models.Doctor.objects.filter(status=True)
    return render(request, 'hospital/admin_view_doctor_specialisation.html', {'doctors': doctors})


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_patient_view(request):
    return render(request, 'hospital/admin_patient.html')


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_view_patient_view(request):
    discharged = models.PatientDischargeDetails.objects.values_list('patientId', flat=True)
    patients = models.Patient.objects.filter(status=True).exclude(id__in=discharged)
    return render(request, 'hospital/admin_view_patient.html', {'patients': patients})


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def delete_patient_from_hospital_view(request, pk):
    patient = models.Patient.objects.get(id=pk)
    user = models.User.objects.get(id=patient.user_id)
    user.delete()
    patient.delete()
    return redirect('admin-view-patient')


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def update_patient_view(request, pk):
    patient = models.Patient.objects.get(id=pk)
    user = models.User.objects.get(id=patient.user_id)
    userForm = forms.AdminUserForm(instance=user)
    patientForm = forms.PatientForm(instance=patient)
    if request.method == 'POST':
        userForm = forms.AdminUserForm(request.POST, instance=user)
        patientForm = forms.PatientForm(request.POST, request.FILES, instance=patient)
        if userForm.is_valid() and patientForm.is_valid():
            # username and password stay as they are
            userForm.save()
            patient = patientForm.save(commit=False)
            patient.status = True
            patient.assignedDoctorId = patientForm.cleaned_data['assignedDoctorId'].user_id
            patient.save()
            return redirect('admin-view-patient')
        print(userForm.errors, patientForm.errors)
    mydict = {'userForm': userForm, 'patientForm': patientForm}
    return render(request, 'hospital/admin_update_patient.html', context=mydict)


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_add_patient_view(request):
    userForm = forms.AdminUserForm()
    patientForm = forms.PatientForm()

    if request.method == 'POST':
        userForm = forms.AdminUserForm(request.POST)
        patientForm = forms.PatientForm(request.POST, request.FILES)

        if userForm.is_valid() and patientForm.is_valid():
            user = User.objects.create_user(
                username='pat_' + get_random_string(8),  # required by Django
                first_name=userForm.cleaned_data['first_name'],
                last_name=userForm.cleaned_data['last_name'],
                email=userForm.cleaned_data['email'],
            )

            patient = patientForm.save(commit=False)
            patient.user = user
            patient.status = True
            patient.assignedDoctorId = patientForm.cleaned_data['assignedDoctorId'].user_id
            patient.save()

            my_patient_group, _ = Group.objects.get_or_create(name='PATIENT')
            my_patient_group.user_set.add(user)
            return redirect('admin-view-patient')

        print(userForm.errors, patientForm.errors)

    mydict = {'userForm': userForm, 'patientForm': patientForm}
    return render(request, 'hospital/admin_add_patient.html', context=mydict)


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_approve_patient_view(request):
    patients = models.Patient.objects.filter(status=False)
    return render(request, 'hospital/admin_approve_patient.html', {'patients': patients})


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def approve_patient_view(request, pk):
    patient = models.Patient.objects.get(id=pk)
    patient.status = True
    patient.save()
    return redirect(reverse('admin-approve-patient'))


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def reject_patient_view(request, pk):
    patient = models.Patient.objects.get(id=pk)
    user = models.User.objects.get(id=patient.user_id)
    user.delete()
    patient.delete()
    return redirect('admin-approve-patient')


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_discharge_patient_view(request):
    discharged = models.PatientDischargeDetails.objects.values_list('patientId', flat=True)
    patients = models.Patient.objects.filter(status=True).exclude(id__in=discharged)
    return render(request, 'hospital/admin_discharge_patient.html', {'patients': patients})

@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def discharge_patient_view(request, pk):
    patient = models.Patient.objects.get(id=pk)
    days = (date.today() - patient.admitDate)
    assignedDoctor = models.User.objects.filter(id=patient.assignedDoctorId)
    d = days.days
    patientDict = {
        'patientId': pk,
        'name': patient.get_name,
        'mobile': patient.mobile,
        'address': patient.address,
        'symptoms': patient.symptoms,
        'admitDate': patient.admitDate,
        'todayDate': date.today(),
        'day': d,
        'assignedDoctorName': assignedDoctor[0].first_name,
    }
    form = forms.BillForm()
    if request.method == 'POST':
        form = forms.BillForm(request.POST)
        if form.is_valid():
            fees = form.cleaned_data
            room = fees['roomCharge'] * d
            total = room + fees['doctorFee'] + fees['medicineCost'] + fees['OtherCharge']
            patientDict.update({
                'roomCharge': room,
                'doctorFee': fees['doctorFee'],
                'medicineCost': fees['medicineCost'],
                'OtherCharge': fees['OtherCharge'],
                'total': total,
            })
            models.PatientDischargeDetails.objects.create(
                patientId=pk,
                patientName=patient.get_name,
                assignedDoctorName=assignedDoctor[0].first_name,
                address=patient.address,
                mobile=patient.mobile,
                symptoms=patient.symptoms,
                admitDate=patient.admitDate,
                releaseDate=date.today(),
                daySpent=d,
                roomCharge=room,
                doctorFee=fees['doctorFee'],
                medicineCost=fees['medicineCost'],
                OtherCharge=fees['OtherCharge'],
                total=total,
            )
            return render(request, 'hospital/patient_final_bill.html', context=patientDict)
    patientDict['form'] = form
    return render(request, 'hospital/patient_generate_bill.html', context=patientDict)


# ---------------------------------------------------------------------------------
# ------------------------ PAYMENT (RAZORPAY) -------------------------------------
# ---------------------------------------------------------------------------------

payment_logger = logging.getLogger(__name__)


def get_razorpay_client():
    return razorpay.Client(auth=(os.environ['RAZORPAY_KEY_ID'],
                                 os.environ['RAZORPAY_KEY_SECRET']))


def pay_bill_view(request, pk):
    if not request.user.is_authenticated:
        return redirect('patientlogin')
    if not is_admin(request.user) and not models.Patient.objects.filter(id=pk, user_id=request.user.id).exists():
        return HttpResponse(status=403)

    bill = models.PatientDischargeDetails.objects.filter(patientId=pk).order_by('-id').first()
    if bill is None:
        return HttpResponse('No bill found.', status=404)

    if request.method != 'POST' or bill.payment_status == 'Paid':
        return render(request, 'hospital/payment.html', {'bill': bill})

    try:
        link = get_razorpay_client().payment_link.create({
            'amount': int(bill.total * 100),  # paise
            'currency': 'INR',
            'reference_id': f'bill-{bill.pk}-{uuid.uuid4().hex[:8]}',
            'description': f'Hospital bill #{bill.pk}',
            'callback_url': request.build_absolute_uri('/payment-callback/'),
            'callback_method': 'get',
        })
    except Exception:
        payment_logger.exception('Could not create payment link')
        return render(request, 'hospital/payment.html',
                      {'bill': bill, 'message': 'Payment is unavailable. Try again later.'})
    return redirect(link['short_url'])


def payment_callback_view(request):
    p = request.GET
    try:
        get_razorpay_client().utility.verify_payment_link_signature({
            'payment_link_id': p['razorpay_payment_link_id'],
            'payment_link_reference_id': p['razorpay_payment_link_reference_id'],
            'payment_link_status': p['razorpay_payment_link_status'],
            'razorpay_payment_id': p['razorpay_payment_id'],
            'razorpay_signature': p['razorpay_signature'],
        })
    except (KeyError, razorpay.errors.SignatureVerificationError):
        return HttpResponse('Payment could not be verified.', status=400)

    bill_id = p['razorpay_payment_link_reference_id'].split('-')[1]
    bill = get_object_or_404(models.PatientDischargeDetails, pk=bill_id)
    message = 'Payment is still pending.'
    if p['razorpay_payment_link_status'] == 'paid':
        bill.payment_status = 'Paid'
        bill.save(update_fields=['payment_status'])
        message = 'Thank you! Your payment was successful.'
    return render(request, 'hospital/payment.html', {'bill': bill, 'message': message})


@csrf_exempt
@require_POST
def razorpay_webhook_view(request):
    secret = os.environ.get('RAZORPAY_WEBHOOK_SECRET')
    if not secret:
        return HttpResponse(status=503)

    body = request.body.decode()
    try:
        get_razorpay_client().utility.verify_webhook_signature(
            body, request.headers.get('X-Razorpay-Signature', ''), secret)
    except razorpay.errors.SignatureVerificationError:
        return HttpResponse(status=400)

    data = json.loads(body)
    if data.get('event') == 'payment_link.paid':
        reference = data['payload']['payment_link']['entity'].get('reference_id') or ''
        parts = reference.split('-')
        if len(parts) == 3 and parts[0] == 'bill' and parts[1].isdigit():
            models.PatientDischargeDetails.objects.filter(pk=parts[1]).update(payment_status='Paid')
    return HttpResponse(status=200)


# ---------------------------------------------------------------------------------
# ------------------------ PDF BILL DOWNLOAD --------------------------------------
# ---------------------------------------------------------------------------------

def render_to_pdf(template_src, context_dict):
    template = get_template(template_src)
    html = template.render(context_dict)
    result = io.BytesIO()
    pdf = pisa.pisaDocument(
        io.BytesIO(html.encode("UTF-8")),
        result,
        encoding='UTF-8'
    )
    if not pdf.err:
        return HttpResponse(result.getvalue(), content_type='application/pdf')
    return None


@login_required(login_url='adminlogin')
def download_pdf_view(request, pk):
    if not is_admin(request.user) and not models.Patient.objects.filter(id=pk, user_id=request.user.id).exists():
        return HttpResponse(status=403)

    bill = models.PatientDischargeDetails.objects.filter(patientId=pk).order_by('-id').first()
    if bill is None:
        return HttpResponse('No bill found.', status=404)

    mydict = {
        'patientName': bill.patientName,
        'assignedDoctorName': bill.assignedDoctorName,
        'address': bill.address,
        'mobile': bill.mobile,
        'symptoms': bill.symptoms,
        'admitDate': bill.admitDate,
        'releaseDate': bill.releaseDate,
        'daySpent': bill.daySpent,
        'medicineCost': bill.medicineCost,
        'roomCharge': bill.roomCharge,
        'doctorFee': bill.doctorFee,
        'OtherCharge': bill.OtherCharge,
        'total': bill.total,
        'payment_status': bill.payment_status,
    }
    return render_to_pdf('hospital/download_bill.html', mydict)


# ---------------------------------------------------------------------------------
# ------------------------ ADMIN APPOINTMENT VIEWS --------------------------------
# ---------------------------------------------------------------------------------

@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_appointment_view(request):
    return render(request, 'hospital/admin_appointment.html')


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_view_appointment_view(request):
    appointments = models.Appointment.objects.filter(status=True)
    return render(request, 'hospital/admin_view_appointment.html', {'appointments': appointments})


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_add_appointment_view(request):
    appointmentForm = forms.AppointmentForm()
    mydict = {'appointmentForm': appointmentForm}
    if request.method == 'POST':
        appointmentForm = forms.AppointmentForm(request.POST)
        mydict['appointmentForm'] = appointmentForm
        if appointmentForm.is_valid():
            appointment = appointmentForm.save(commit=False)
            appointment.doctorId = appointmentForm.cleaned_data['doctorId'].user_id
            appointment.patientId = appointmentForm.cleaned_data['patientId'].user_id
            appointment.doctorName = appointmentForm.cleaned_data['doctorId'].user.first_name
            appointment.patientName = appointmentForm.cleaned_data['patientId'].user.first_name
            appointment.status = True
            appointment.save()
            return redirect('admin-view-appointment')
    return render(request, 'hospital/admin_add_appointment.html', context=mydict)


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_approve_appointment_view(request):
    appointments = models.Appointment.objects.filter(status=False)
    return render(request, 'hospital/admin_approve_appointment.html', {'appointments': appointments})


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def approve_appointment_view(request, pk):
    appointment = models.Appointment.objects.get(id=pk)
    appointment.status = True
    appointment.save()
    return redirect(reverse('admin-approve-appointment'))


@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def reject_appointment_view(request, pk):
    appointment = models.Appointment.objects.get(id=pk)
    appointment.delete()
    return redirect('admin-approve-appointment')


# ---------------------------------------------------------------------------------
# ------------------------ DOCTOR RELATED VIEWS -----------------------------------
# ---------------------------------------------------------------------------------

@login_required(login_url='doctorlogin')
@user_passes_test(is_doctor)
def doctor_dashboard_view(request):
    patientcount = models.Patient.objects.filter(status=True, assignedDoctorId=request.user.id).count()
    appointmentcount = models.Appointment.objects.filter(status=True, doctorId=request.user.id).count()
    patientdischarged = models.PatientDischargeDetails.objects.distinct().filter(assignedDoctorName=request.user.first_name).count()
    appointments = models.Appointment.objects.filter(status=True, doctorId=request.user.id).order_by('-id')
    patientid = [a.patientId for a in appointments]
    patients = models.Patient.objects.filter(status=True, user_id__in=patientid).order_by('-id')
    appointments = zip(appointments, patients)
    mydict = {
        'patientcount': patientcount,
        'appointmentcount': appointmentcount,
        'patientdischarged': patientdischarged,
        'appointment_list': models.Appointment.objects.filter(status=True, doctorId=request.user.id).order_by('-id'),
        'appointments': appointments,
        'doctor': models.Doctor.objects.get(user_id=request.user.id),
    }
    return render(request, 'hospital/doctor_dashboard.html', context=mydict)


@login_required(login_url='doctorlogin')
@user_passes_test(is_doctor)
def doctor_patient_view(request):
    mydict = {
        'doctor': models.Doctor.objects.get(user_id=request.user.id),
    }
    return render(request, 'hospital/doctor_patient.html', context=mydict)


@login_required(login_url='doctorlogin')
@user_passes_test(is_doctor)
def doctor_view_patient_view(request):
    patients = models.Patient.objects.filter(status=True, assignedDoctorId=request.user.id)
    doctor = models.Doctor.objects.get(user_id=request.user.id)
    return render(request, 'hospital/doctor_view_patient.html', {'patients': patients, 'doctor': doctor})


@login_required(login_url='doctorlogin')
@user_passes_test(is_doctor)
def search_view(request):
    doctor = models.Doctor.objects.get(user_id=request.user.id)
    query = request.GET.get('query', '').strip()[:50]
    patients = models.Patient.objects.filter(status=True, assignedDoctorId=request.user.id).filter(
        Q(symptoms__icontains=query) | Q(user__first_name__icontains=query)
    )
    return render(request, 'hospital/doctor_view_patient.html', {'patients': patients, 'doctor': doctor})


@login_required(login_url='doctorlogin')
@user_passes_test(is_doctor)
def doctor_view_discharge_patient_view(request):
    dischargedpatients = models.PatientDischargeDetails.objects.distinct().filter(assignedDoctorName=request.user.first_name)
    doctor = models.Doctor.objects.get(user_id=request.user.id)
    return render(request, 'hospital/doctor_view_discharge_patient.html', {'dischargedpatients': dischargedpatients, 'doctor': doctor})


@login_required(login_url='doctorlogin')
@user_passes_test(is_doctor)
def doctor_appointment_view(request):
    doctor = models.Doctor.objects.get(user_id=request.user.id)
    return render(request, 'hospital/doctor_appointment.html', {'doctor': doctor})


@login_required(login_url='doctorlogin')
@user_passes_test(is_doctor)
def doctor_view_appointment_view(request):
    doctor = models.Doctor.objects.get(user_id=request.user.id)
    appointments = models.Appointment.objects.filter(status=True, doctorId=request.user.id)
    patientid = [a.patientId for a in appointments]
    patients = models.Patient.objects.filter(status=True, user_id__in=patientid)
    appointments = zip(appointments, patients)
    return render(request, 'hospital/doctor_view_appointment.html', {'appointments': appointments, 'doctor': doctor})


@login_required(login_url='doctorlogin')
@user_passes_test(is_doctor)
def doctor_delete_appointment_view(request):
    doctor = models.Doctor.objects.get(user_id=request.user.id)
    appointments = models.Appointment.objects.filter(status=True, doctorId=request.user.id)
    patientid = [a.patientId for a in appointments]
    patients = models.Patient.objects.filter(status=True, user_id__in=patientid)
    appointments = zip(appointments, patients)
    return render(request, 'hospital/doctor_delete_appointment.html', {'appointments': appointments, 'doctor': doctor})


@login_required(login_url='doctorlogin')
@user_passes_test(is_doctor)
def delete_appointment_view(request, pk):
    # a doctor can delete only their own appointments
    appointment = get_object_or_404(models.Appointment, id=pk, doctorId=request.user.id)
    appointment.delete()
    doctor = models.Doctor.objects.get(user_id=request.user.id)
    appointments = models.Appointment.objects.filter(status=True, doctorId=request.user.id)
    patientid = [a.patientId for a in appointments]
    patients = models.Patient.objects.filter(status=True, user_id__in=patientid)
    appointments = zip(appointments, patients)
    return render(request, 'hospital/doctor_delete_appointment.html', {'appointments': appointments, 'doctor': doctor})


# ---------------------------------------------------------------------------------
# ------------------------ PATIENT RELATED VIEWS ----------------------------------
# ---------------------------------------------------------------------------------

@login_required(login_url='patientlogin')
@user_passes_test(is_patient)
def patient_dashboard_view(request):
    patient = models.Patient.objects.get(user_id=request.user.id)
    doctor = models.Doctor.objects.get(user_id=patient.assignedDoctorId)
    mydict = {
        'patient': patient,
        'doctorName': doctor.get_name,
        'doctorMobile': doctor.mobile,
        'doctorAddress': doctor.address,
        'symptoms': patient.symptoms,
        'doctorDepartment': doctor.department,
        'admitDate': patient.admitDate,
    }
    return render(request, 'hospital/patient_dashboard.html', context={**mydict,'all_doctors':models.Doctor.objects.filter(status=True)})


@login_required(login_url='patientlogin')
@user_passes_test(is_patient)
def patient_appointment_view(request):
    patient = models.Patient.objects.get(user_id=request.user.id)
    return render(request, 'hospital/patient_appointment.html', {'patient': patient})


@login_required(login_url='patientlogin')
@user_passes_test(is_patient)
def patient_book_appointment_view(request):
    appointmentForm = forms.PatientAppointmentForm()
    patient = models.Patient.objects.get(user_id=request.user.id)
    message = None
    mydict = {'appointmentForm': appointmentForm, 'patient': patient, 'message': message}
    if request.method == 'POST':
        appointmentForm = forms.PatientAppointmentForm(request.POST)
        mydict['appointmentForm'] = appointmentForm
        if appointmentForm.is_valid():
            appointment = appointmentForm.save(commit=False)
            appointment.doctorId = appointmentForm.cleaned_data['doctorId'].user_id
            appointment.patientId = request.user.id
            appointment.doctorName = appointmentForm.cleaned_data['doctorId'].user.first_name
            appointment.patientName = request.user.first_name
            appointment.status = False
            appointment.save()
            return redirect('patient-view-appointment')
    return render(request, 'hospital/patient_book_appointment.html', context=mydict)


@login_required(login_url='patientlogin')
@user_passes_test(is_patient)
def patient_view_doctor_view(request):
    doctors = models.Doctor.objects.filter(status=True)
    patient = models.Patient.objects.get(user_id=request.user.id)
    return render(request, 'hospital/patient_view_doctor.html', {'patient': patient, 'doctors': doctors})


@login_required(login_url='patientlogin')
@user_passes_test(is_patient)
def search_doctor_view(request):
    patient = models.Patient.objects.get(user_id=request.user.id)
    query = request.GET.get('query', '').strip()[:50]
    doctors = models.Doctor.objects.filter(status=True).filter(
        Q(department__icontains=query) | Q(user__first_name__icontains=query)
    )
    return render(request, 'hospital/patient_view_doctor.html', {'patient': patient, 'doctors': doctors})


@login_required(login_url='patientlogin')
@user_passes_test(is_patient)
def patient_view_appointment_view(request):
    patient = models.Patient.objects.get(user_id=request.user.id)
    appointments = models.Appointment.objects.filter(patientId=request.user.id)
    return render(request, 'hospital/patient_view_appointment.html', {'appointments': appointments, 'patient': patient})


@login_required(login_url='patientlogin')
@user_passes_test(is_patient)
def patient_discharge_view(request):
    patient = models.Patient.objects.get(user_id=request.user.id)
    dischargeDetails = models.PatientDischargeDetails.objects.filter(patientId=patient.id).order_by('-id')[:1]
    if dischargeDetails:
        patientDict = {
            'is_discharged': True,
            'patient': patient,
            'patientId': patient.id,
            'patientName': patient.get_name,
            'assignedDoctorName': dischargeDetails[0].assignedDoctorName,
            'address': patient.address,
            'mobile': patient.mobile,
            'symptoms': patient.symptoms,
            'admitDate': patient.admitDate,
            'releaseDate': dischargeDetails[0].releaseDate,
            'daySpent': dischargeDetails[0].daySpent,
            'medicineCost': dischargeDetails[0].medicineCost,
            'roomCharge': dischargeDetails[0].roomCharge,
            'doctorFee': dischargeDetails[0].doctorFee,
            'OtherCharge': dischargeDetails[0].OtherCharge,
            'total': dischargeDetails[0].total,
            'payment_status': dischargeDetails[0].payment_status,
        }
    else:
        patientDict = {
            'is_discharged': False,
            'patient': patient,
            'patientId': request.user.id,
        }
    return render(request, 'hospital/patient_discharge.html', context=patientDict)


# ---------------------------------------------------------------------------------
# ------------------------ ABOUT US & CONTACT US ----------------------------------
# ---------------------------------------------------------------------------------

def aboutus_view(request):
    return render(request, 'hospital/aboutus.html')


def contactus_view(request):
    sub = forms.ContactusForm()
    if request.method == 'POST':
        sub = forms.ContactusForm(request.POST)
        if sub.is_valid():
            email = sub.cleaned_data['Email']
            name = sub.cleaned_data['Name']
            message = sub.cleaned_data['Message']
            send_mail(
                str(name) + ' || ' + str(email),
                message,
                settings.EMAIL_HOST_USER,
                settings.EMAIL_RECEIVING_USER,
                fail_silently=False
            )
            return render(request, 'hospital/contactussuccess.html')
    return render(request, 'hospital/contactus.html', {'form': sub})

# ----- Forgot username -----
logger = logging.getLogger('django.contrib.auth')


def forgot_username(request):
    sent = False
    if request.method == 'POST':
        email = request.POST.get('email', '').strip()
        names = list(User.objects.filter(email__iexact=email, is_active=True)
                     .values_list('username', flat=True)) if email else []
        if names:
            try:
                send_mail('Your Hospital Management username',
                          'Your username(s):\n' + '\n'.join(names),
                          None, [email])
            except Exception:
                logger.exception('Failed to send username email')
        sent = True  # same message either way, so emails can't be probed
    return render(request, 'hospital/forgot_username.html', {'sent': sent})

from django.utils.html import format_html_join

@login_required(login_url='adminlogin')
@user_passes_test(is_admin)
def admin_delete_discharged_view(request):
    bills = models.PatientDischargeDetails.objects.order_by('id')
    status = {b.patientId: b.payment_status for b in bills}  # latest bill wins
    patients = models.Patient.objects.filter(id__in=status)

    if request.method == 'POST':
        patient = get_object_or_404(patients, pk=request.POST.get('patient_id'))
        patient.user.delete()
        return redirect(request.path)

    patients = list(patients)
    for p in patients:
        p.bill_status = status[p.id]
    return render(request, 'hospital/delete_discharged.html', {'patients': patients})

# ----- Owner-only admin delete -----
import os
from django.shortcuts import render, redirect, get_object_or_404

@login_required(login_url='/admin/login/')
def manage_admins_view(request):
    owner = os.environ.get('OWNER_USERNAME')
    if not (request.user.is_superuser and request.user.username == owner):
        return HttpResponse('<link rel="stylesheet" href="https://stackpath.bootstrapcdn.com/bootstrap/4.3.1/css/bootstrap.min.css"><div class="container mt-3"><a href="/admin-dashboard" class="btn btn-outline-secondary btn-sm mb-3">&larr; Dashboard</a><p>Only the owner can open this page.</p></div>', status=403)

    admins = User.objects.filter(groups__name='ADMIN').exclude(pk=request.user.pk)

    if request.method == 'POST':
        get_object_or_404(admins, pk=request.POST.get('user_id')).delete()
        return redirect(request.path)

    return render(request, 'hospital/manage_admins.html', {'admins': admins})
