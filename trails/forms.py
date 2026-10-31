from django import forms
from django.utils import timezone
from .models import Trail, GroupHike, SafetyPlan

class GroupHikeForm(forms.ModelForm):

    class Meta:
        model = GroupHike

        fields = [
            "title",
            "trail",
            "organizer_name",
            "date",
            "meeting_time",
            "max_spots",
            "description",
        ]

        widgets = {
            "date": forms.DateInput(
                attrs={"type": "date"},
                format="%Y-%m-%d"
            ),
            "meeting_time": forms.TimeInput(
                attrs={"type": "time"},
                format="%H:%M"
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["trail"].queryset = Trail.objects.filter(
            latitude__isnull=False,
            longitude__isnull=False
        )

    def clean_date(self):
        date = self.cleaned_data["date"]

        if date < timezone.localdate():
            raise forms.ValidationError(
                "Please choose today or a future date."
            )

        return date


class JoinHikeForm(forms.Form):
    nickname = forms.CharField(max_length=40)
    email = forms.EmailField()

    show_in_list = forms.BooleanField(
        required=False
    )

class SafetyPlanForm(forms.ModelForm):

    expected_return = forms.DateTimeField(
        label="Expected safe return (Almaty time)",
        input_formats=["%Y-%m-%dT%H:%M"],
        widget=forms.DateTimeInput(
            attrs={"type": "datetime-local"},
            format="%Y-%m-%dT%H:%M"
        )
    )

    class Meta:
        model = SafetyPlan

        fields = [
            "nickname",
            "trail",
            "expected_return"
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["trail"].queryset = Trail.objects.filter(
            latitude__isnull=False,
            longitude__isnull=False
        )

    def clean_expected_return(self):
        expected_return = self.cleaned_data["expected_return"]

        if expected_return <= timezone.now():
            raise forms.ValidationError(
                "Please choose a future return time."
            )

        return expected_return
    
