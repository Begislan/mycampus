from django import forms
from django.contrib.auth import get_user_model

from .models import Meeting

User = get_user_model()


class MeetingForm(forms.ModelForm):
    class Meta:
        model = Meeting
        fields = ["title", "description", "scheduled_at", "invitees"]
        widgets = {
            "scheduled_at": forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
            "description": forms.Textarea(attrs={"rows": 3}),
            "invitees": forms.CheckboxSelectMultiple,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        users = User.objects.filter(is_active=True).order_by("last_name", "first_name", "username")
        self.fields["invitees"].queryset = users
        self.fields["invitees"].label_from_instance = lambda u: u.get_full_name() or u.username
        self.fields["scheduled_at"].input_formats = ["%Y-%m-%dT%H:%M"]
        if not self.instance.pk:
            self.fields["invitees"].initial = users  # по умолчанию — все сотрудники
