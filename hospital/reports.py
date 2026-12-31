from django.contrib.auth.decorators import login_required, user_passes_test
from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse, Http404
from django.utils.http import content_disposition_header
from . import models

def is_admin(u):
    return u.groups.filter(name='ADMIN').exists()

@login_required(login_url='adminlogin')
@user_passes_test(is_admin, login_url='adminlogin')
def admin_reports(request):
    error = ''
    if request.method == 'POST':
        if 'toggle' in request.POST:
            r = get_object_or_404(models.PatientReport, pk=request.POST['toggle'])
            r.visible = not r.visible
            r.save(update_fields=['visible'])
            return redirect('admin-reports')
        f = request.FILES.get('file')
        if f and f.size <= 5*1024*1024 and f.name.lower().endswith(('.pdf', '.jpg', '.jpeg', '.png')):
            p = get_object_or_404(models.Patient, pk=request.POST['patient'])
            models.PatientReport.objects.create(patient=p, title=request.POST['title'][:100], filename=f.name[-100:], data=f.read())
            return redirect('admin-reports')
        error = 'Choose a PDF, JPG or PNG up to 5 MB.'
    return render(request, 'hospital/reports_admin.html', {
        'patients': models.Patient.objects.filter(status=True),
        'reports': models.PatientReport.objects.defer('data').order_by('-id'),
        'error': error})

@login_required(login_url='patientlogin')
def patient_reports(request):
    reports = models.PatientReport.objects.filter(patient__user=request.user).defer('data').order_by('-id')
    return render(request, 'hospital/reports_patient.html', {'reports': reports})

@login_required(login_url='patientlogin')
def download_report(request, pk):
    r = get_object_or_404(models.PatientReport, pk=pk)
    if not (is_admin(request.user) or (r.visible and r.patient.user_id == request.user.id)):
        raise Http404
    res = HttpResponse(bytes(r.data), content_type='application/octet-stream')
    res['Content-Disposition'] = content_disposition_header(True, r.filename)
    return res