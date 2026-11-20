from django import forms
from decimal import Decimal
from .models import BillingPolicy, PackageVersion, ManualPayment


class PolicyForm(forms.ModelForm):
    class Meta:
        model = BillingPolicy
        fields = ['trial_enabled','trial_days','automatic_grace_days','max_extension_days']
        labels = {'trial_days':'Default trial days','automatic_grace_days':'Monthly automatic grace days','max_extension_days':'Maximum monthly extension days'}


class TrialForm(PolicyForm):
    class Meta(PolicyForm.Meta):
        fields = ['trial_enabled', 'trial_days']
        widgets = {'trial_enabled':forms.CheckboxInput(attrs={'role':'switch'}),
                   'trial_days':forms.NumberInput(attrs={'min':1,'max':366})}


class MonthlyGraceForm(PolicyForm):
    class Meta(PolicyForm.Meta):
        fields = ['automatic_grace_days', 'max_extension_days']


class PackageForm(forms.ModelForm):
    class Meta:
        model = PackageVersion
        fields = ['name','version','billing_type','mode','price','currency','bundle_size','share_percent','minimum_profit']
        labels = {'billing_type':'Package type','price':'Monthly price / one-time joining fee',
                  'bundle_size':'Monthly bundle size / profit-sharing account limit',
                  'share_percent':'Default profit share (%)','minimum_profit':'Minimum daily net profit (money amount)'}
        help_texts = {'minimum_profit':'Profit must exceed this amount. The percentage then applies to the whole daily net profit.',
                      'version':'Use a new version to change published terms.',
                      'mode':'For profit sharing choose Account bundle; the price is charged once.'}

    def _post_clean(self):
        # A new active profit version replaces the old active version in one
        # transaction. Validate fields here; publication validates constraints.
        from django.forms.models import construct_instance
        self.instance = construct_instance(self,self.instance,self._meta.fields,self._meta.exclude)
        try:
            self.instance.full_clean(exclude=self._get_validation_exclusions(),validate_unique=False,validate_constraints=False)
        except forms.ValidationError as exc:
            self._update_errors(exc)


class ProfitPackageForm(PackageForm):
    class Meta(PackageForm.Meta):
        fields = ['name','version','price','currency','bundle_size','share_percent','minimum_profit']
        labels = {'name':'Package name', 'price':'One-time joining fee', 'bundle_size':'Account limit',
                  'share_percent':'Daily profit share (%)', 'minimum_profit':'Minimum daily net profit'}


class PaymentForm(forms.Form):
    amount = forms.DecimalField(min_value=Decimal('.01'), max_digits=12, decimal_places=2)
    currency = forms.CharField(max_length=4)
    paid_at = forms.DateTimeField(label='Actual payment time (UTC)', widget=forms.DateTimeInput(attrs={'type':'datetime-local'}))
    method = forms.ChoiceField(choices=ManualPayment._meta.get_field('method').choices)
    reference = forms.CharField(max_length=120, label='Unique payment reference')
    note = forms.CharField(required=False,max_length=300,widget=forms.Textarea(attrs={'rows':2}))
    confirmed = forms.BooleanField(label='I verified that this payment was received.')


class SelectionForm(forms.Form):
    package = forms.ModelChoiceField(queryset=PackageVersion.objects.filter(active=True))
    trial = forms.BooleanField(required=False,initial=True,label='Start with the free trial (one activated account)')
    slots = forms.IntegerField(min_value=1,max_value=1000,initial=1,label='Paid account allowance')


class RateForm(forms.Form):
    rate = forms.DecimalField(required=False,min_value=0,max_value=100,max_digits=5,decimal_places=2,
        label='Customer profit share (%)',help_text='Leave blank for the package rate. After enrollment, changes take effect next UTC day; existing invoices do not change.')
