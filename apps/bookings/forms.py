from django import forms


class SlotDateForm(forms.Form):
    date = forms.DateField()
