from django import forms


class SlotDateForm(forms.Form):
    date = forms.DateField()


class SlotStartForm(forms.Form):
    start = forms.DateTimeField()
