from django import forms
from .models import Reservation
from datetime import time, timedelta, datetime

class ReservationForm(forms.ModelForm):
    TIME_CHOICES = [
        (t.strftime("%H:%M"), t.strftime("%I:%M %p"))
        for t in [datetime.strptime(f"{hour}:{minute}", "%H:%M").time()
                  for hour in range(9, 24) for minute in (0, 30)]
    ]

    reservation_date = forms.DateField(
        widget=forms.DateInput(attrs={'type': 'date'})
    )
    reservation_time = forms.ChoiceField(
        choices=TIME_CHOICES,
        widget=forms.Select()
    )

    class Meta:
        model = Reservation
        fields = ['name', 'reservation_date', 'reservation_time']

    def clean(self):
        cleaned_data = super().clean()
        date = cleaned_data.get('reservation_date')
        time_value = cleaned_data.get('reservation_time')

        if date and time_value:
            if Reservation.objects.filter(reservation_date=date, reservation_time=time_value).exists():
                raise forms.ValidationError("This time slot is already booked for that date.")

        return cleaned_data
