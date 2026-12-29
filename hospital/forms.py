from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.files.uploadedfile import UploadedFile
from django.core.validators import FileExtensionValidator, RegexValidator

from . import models


# ---------------------- Reusable validators ----------------------
name_validator = RegexValidator(
    r"^[A-Za-z][A-Za-z .'-]*$", "Use letters, spaces, dots, apostrophes or hyphens only.")
mobile_validator = RegexValidator(
    r"^[6-9]\d{9}$", "Enter a valid 10-digit mobile number starting with 6, 7, 8 or 9.")
MAX_IMAGE_MB = 2
MAX_CHARGE = 10_000_000


def min_length(value, length, label):
    value = value.strip()
    if len(value) < length:
        raise forms.ValidationError(f"{label} must be at least {length} characters.")
    return value


def check_image(image):
    # Only check newly uploaded files, not the picture already saved
    if isinstance(image, UploadedFile):
        FileExtensionValidator(['jpg', 'jpeg', 'png'])(image)
        if image.size > MAX_IMAGE_MB * 1024 * 1024:
            raise forms.ValidationError(f"Image must be smaller than {MAX_IMAGE_MB} MB.")
    return image


# ---------------------- User forms ----------------------
class NameEmailForm(forms.ModelForm):
    """First name, last name and email checks shared by all user forms."""
    first_name = forms.CharField(max_length=30, validators=[name_validator])
    last_name = forms.CharField(max_length=30, validators=[name_validator])
    email = forms.EmailField(max_length=254)

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if email and User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email


class SignupForm(NameEmailForm):
    username = forms.CharField(min_length=4, max_length=30, validators=[User.username_validator])
    password = forms.CharField(widget=forms.PasswordInput())
    confirm_password = forms.CharField(widget=forms.PasswordInput())

    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'username', 'email', 'password']

    def clean_username(self):
        username = self.cleaned_data['username']
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("This username is already taken.")
        return username

    def clean(self):
        data = super().clean()
        password = data.get('password')
        confirm = data.get('confirm_password')
        if password and confirm and password != confirm:
            self.add_error('confirm_password', "Passwords do not match.")
        if password:
            user = User(username=data.get('username', ''), email=data.get('email', ''),
                        first_name=data.get('first_name', ''), last_name=data.get('last_name', ''))
            try:
                validate_password(password, user)
            except forms.ValidationError as error:
                self.add_error('password', error)
        return data


class AdminSigupForm(SignupForm):
    pass


class DoctorUserForm(SignupForm):
    pass


class PatientUserForm(SignupForm):
    pass


# Used when the admin adds or updates a doctor / patient (email is optional)
class AdminUserForm(NameEmailForm):
    email = forms.EmailField(max_length=254, required=False)

    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email']


# ---------------------- Doctor / Patient ----------------------
# 'status' is left out on purpose, so nobody can approve themselves at signup
class DoctorForm(forms.ModelForm):
    mobile = forms.CharField(max_length=10, validators=[mobile_validator])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # pages that list people need a picture, so it is compulsory
        self.fields['profile_pic'].required = True

    class Meta:
        model = models.Doctor
        fields = ['address', 'mobile', 'department', 'profile_pic']

    def clean_address(self):
        return min_length(self.cleaned_data['address'], 5, "Address")

    def clean_profile_pic(self):
        return check_image(self.cleaned_data.get('profile_pic'))


class PatientForm(forms.ModelForm):
    mobile = forms.CharField(max_length=10, validators=[mobile_validator])
    assignedDoctorId = forms.ModelChoiceField(
        queryset=models.Doctor.objects.filter(status=True),
        empty_label="Name and Department", to_field_name="user_id")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['profile_pic'].required = True

    class Meta:
        model = models.Patient
        fields = ['address', 'mobile', 'symptoms', 'profile_pic']

    def clean_address(self):
        return min_length(self.cleaned_data['address'], 5, "Address")

    def clean_symptoms(self):
        return min_length(self.cleaned_data['symptoms'], 3, "Symptoms")

    def clean_profile_pic(self):
        return check_image(self.cleaned_data.get('profile_pic'))


# ---------------------- Appointments ----------------------
class PatientAppointmentForm(forms.ModelForm):
    doctorId = forms.ModelChoiceField(
        queryset=models.Doctor.objects.filter(status=True),
        empty_label="Doctor Name and Department", to_field_name="user_id")

    class Meta:
        model = models.Appointment
        fields = ['description']

    def clean_description(self):
        return min_length(self.cleaned_data['description'], 10, "Description")


class AppointmentForm(PatientAppointmentForm):
    patientId = forms.ModelChoiceField(
        queryset=models.Patient.objects.filter(status=True),
        empty_label="Patient Name and Symptoms", to_field_name="user_id")


# ---------------------- Bill ----------------------
class BillForm(forms.Form):
    roomCharge = forms.IntegerField(label="Room charge", min_value=0, max_value=MAX_CHARGE)
    doctorFee = forms.IntegerField(label="Doctor fee", min_value=0, max_value=MAX_CHARGE)
    medicineCost = forms.IntegerField(label="Medicine cost", min_value=0, max_value=MAX_CHARGE)
    OtherCharge = forms.IntegerField(label="Other charge", min_value=0, max_value=MAX_CHARGE)


# ---------------------- Contact us ----------------------
class ContactusForm(forms.Form):
    Name = forms.CharField(max_length=30, validators=[name_validator])
    Email = forms.EmailField()
    Message = forms.CharField(min_length=10, max_length=500,
                              widget=forms.Textarea(attrs={'rows': 3, 'cols': 30}))


# ----- Reset username and password together -----
from django.contrib.auth.forms import SetPasswordForm
from django.contrib.auth.models import User


class ResetUsernamePasswordForm(SetPasswordForm):
    username = forms.CharField(max_length=150, validators=[User.username_validator])

    def __init__(self, user, *args, **kwargs):
        super().__init__(user, *args, **kwargs)
        self.fields['username'].initial = user.username

    def clean_username(self):
        username = self.cleaned_data['username']
        if User.objects.filter(username__iexact=username).exclude(pk=self.user.pk).exists():
            raise forms.ValidationError('This username is already taken.')
        return username

    def save(self, commit=True):
        self.user.username = self.cleaned_data['username']
        return super().save(commit)
