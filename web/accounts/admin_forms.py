"""Maintenance user forms must preserve the email sign-in identity."""
from django import forms
from django.contrib.auth.forms import AdminUserCreationForm, UserChangeForm
from .models import User


class EmailIdentityForm:
    def clean_email(self):
        email=self.cleaned_data['email'].strip().lower()
        query=User.objects.filter(email__iexact=email)
        if self.instance.pk:
            query=query.exclude(pk=self.instance.pk)
        if query.exists():
            raise forms.ValidationError('A user with this email already exists.')
        return email


class PlatformUserCreationForm(EmailIdentityForm, AdminUserCreationForm):
    class Meta(AdminUserCreationForm.Meta):
        model=User
        fields=('username','email')


class PlatformUserChangeForm(EmailIdentityForm, UserChangeForm):
    class Meta(UserChangeForm.Meta):
        model=User
        fields='__all__'
