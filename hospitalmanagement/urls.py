from django.conf import settings
from django.contrib import admin
from django.urls import path, re_path
from django.views.static import serve
from hospital import views
from hospital.forms import ResetUsernamePasswordForm
from django.contrib.auth import views as auth_views


# ---------------------------------------------------------------------------------
# ------------------------ GENERAL URLS -------------------------------------------
# ---------------------------------------------------------------------------------

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.home_view, name='home'),

    path('aboutus', views.aboutus_view, name='aboutus'),
    path('contactus', views.contactus_view, name='contactus'),

    path('adminclick', views.adminclick_view, name='adminclick'),
    path('doctorclick', views.doctorclick_view, name='doctorclick'),
    path('patientclick', views.patientclick_view, name='patientclick'),
    path('razorpay-webhook/', views.razorpay_webhook_view),
    path('pay/<int:pk>', views.pay_bill_view),
    path('payment-callback/', views.payment_callback_view),
    path('delete-discharged/', views.admin_delete_discharged_view),
    path('manage-admins/', views.manage_admins_view),

    # ---------- SIGNUP ----------
    path('adminsignup', views.admin_signup_view, name='adminsignup'),
    path('approve-admin/<str:token>/', views.approve_admin_view, name='approve-admin'),
    path('doctorsignup', views.doctor_signup_view, name='doctorsignup'),
    path('patientsignup', views.patient_signup_view, name='patientsignup'),

    # ---------- LOGIN ----------
    path('adminlogin', views.adminlogin_view, name='adminlogin'),
    path('doctorlogin', views.doctorlogin_view, name='doctorlogin'),
    path('patientlogin', views.patientlogin_view, name='patientlogin'),

    # ---------- FORGOT PASSWORD ----------
    path('forgot-username/', views.forgot_username, name='forgot_username'),
    path('forgot-password/', auth_views.PasswordResetView.as_view(
        template_name='hospital/password_reset.html'), name='password_reset'),
    path('forgot-password/sent/', auth_views.PasswordResetDoneView.as_view(
        template_name='hospital/password_reset_done.html'), name='password_reset_done'),
    path('reset/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(
        template_name='hospital/password_reset_confirm.html',
        form_class=ResetUsernamePasswordForm), name='password_reset_confirm'),
    path('reset/done/', auth_views.PasswordResetCompleteView.as_view(
        template_name='hospital/password_reset_complete.html'), name='password_reset_complete'),

    # ---------- AFTER LOGIN & LOGOUT ----------
    path('afterlogin', views.afterlogin_view, name='afterlogin'),
    path('logout', views.logout_view, name='logout'),
]


# ---------------------------------------------------------------------------------
# ------------------------ ADMIN URLS ---------------------------------------------
# ---------------------------------------------------------------------------------

urlpatterns += [
    path('admin-dashboard', views.admin_dashboard_view, name='admin-dashboard'),

    # Doctor management
    path('admin-doctor', views.admin_doctor_view, name='admin-doctor'),
    path('admin-view-doctor', views.admin_view_doctor_view, name='admin-view-doctor'),
    path('admin-add-doctor', views.admin_add_doctor_view, name='admin-add-doctor'),
    path('update-doctor/<int:pk>', views.update_doctor_view, name='update-doctor'),
    path('delete-doctor-from-hospital/<int:pk>', views.delete_doctor_from_hospital_view, name='delete-doctor-from-hospital'),
    path('admin-approve-doctor', views.admin_approve_doctor_view, name='admin-approve-doctor'),
    path('approve-doctor/<int:pk>', views.approve_doctor_view, name='approve-doctor'),
    path('reject-doctor/<int:pk>', views.reject_doctor_view, name='reject-doctor'),
    path('admin-view-doctor-specialisation', views.admin_view_doctor_specialisation_view, name='admin-view-doctor-specialisation'),

    # Patient management
    path('admin-patient', views.admin_patient_view, name='admin-patient'),
    path('admin-view-patient', views.admin_view_patient_view, name='admin-view-patient'),
    path('admin-add-patient', views.admin_add_patient_view, name='admin-add-patient'),
    path('update-patient/<int:pk>', views.update_patient_view, name='update-patient'),
    path('delete-patient-from-hospital/<int:pk>', views.delete_patient_from_hospital_view, name='delete-patient-from-hospital'),
    path('admin-approve-patient', views.admin_approve_patient_view, name='admin-approve-patient'),
    path('approve-patient/<int:pk>', views.approve_patient_view, name='approve-patient'),
    path('reject-patient/<int:pk>', views.reject_patient_view, name='reject-patient'),
    path('admin-discharge-patient', views.admin_discharge_patient_view, name='admin-discharge-patient'),
    path('discharge-patient/<int:pk>', views.discharge_patient_view, name='discharge-patient'),
    path('download-pdf/<int:pk>', views.download_pdf_view, name='download-pdf'),

    # Appointment management
    path('admin-appointment', views.admin_appointment_view, name='admin-appointment'),
    path('admin-view-appointment', views.admin_view_appointment_view, name='admin-view-appointment'),
    path('admin-add-appointment', views.admin_add_appointment_view, name='admin-add-appointment'),
    path('admin-approve-appointment', views.admin_approve_appointment_view, name='admin-approve-appointment'),
    path('approve-appointment/<int:pk>', views.approve_appointment_view, name='approve-appointment'),
    path('reject-appointment/<int:pk>', views.reject_appointment_view, name='reject-appointment'),
]


# ---------------------------------------------------------------------------------
# ------------------------ DOCTOR URLS --------------------------------------------
# ---------------------------------------------------------------------------------

urlpatterns += [
    path('doctor-dashboard', views.doctor_dashboard_view, name='doctor-dashboard'),
    path('search', views.search_view, name='search'),

    path('doctor-patient', views.doctor_patient_view, name='doctor-patient'),
    path('doctor-view-patient', views.doctor_view_patient_view, name='doctor-view-patient'),
    path('doctor-view-discharge-patient', views.doctor_view_discharge_patient_view, name='doctor-view-discharge-patient'),

    path('doctor-appointment', views.doctor_appointment_view, name='doctor-appointment'),
    path('doctor-view-appointment', views.doctor_view_appointment_view, name='doctor-view-appointment'),
    path('doctor-delete-appointment', views.doctor_delete_appointment_view, name='doctor-delete-appointment'),
    path('delete-appointment/<int:pk>', views.delete_appointment_view, name='delete-appointment'),
]


# ---------------------------------------------------------------------------------
# ------------------------ PATIENT URLS -------------------------------------------
# ---------------------------------------------------------------------------------

urlpatterns += [
    path('patient-dashboard', views.patient_dashboard_view, name='patient-dashboard'),
    path('patient-appointment', views.patient_appointment_view, name='patient-appointment'),
    path('patient-book-appointment', views.patient_book_appointment_view, name='patient-book-appointment'),
    path('patient-view-appointment', views.patient_view_appointment_view, name='patient-view-appointment'),
    path('patient-view-doctor', views.patient_view_doctor_view, name='patient-view-doctor'),
    path('searchdoctor', views.search_doctor_view, name='searchdoctor'),
    path('patient-discharge', views.patient_discharge_view, name='patient-discharge'),
]


# Serves uploaded pictures (also works when DEBUG is False)
urlpatterns += [
    re_path(r'^media/(?P<path>.*)$', serve, {'document_root': settings.MEDIA_ROOT}),
]

from django.urls import path as report_path
from hospital import reports
urlpatterns += [
    report_path('admin-reports/', reports.admin_reports, name='admin-reports'),
    report_path('patient-reports/', reports.patient_reports, name='patient-reports'),
    report_path('report/<int:pk>/', reports.download_report),
]
import os
from django.http import HttpResponse
urlpatterns += [path('version', lambda r: HttpResponse(os.environ.get('RENDER_GIT_COMMIT', 'local')))]
