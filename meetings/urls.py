from django.urls import path
from . import views

urlpatterns = [
    path("", views.meeting_list, name="meeting_list"),
    path("meetings/new/", views.meeting_create, name="meeting_create"),
    path("meetings/<int:pk>/", views.meeting_detail, name="meeting_detail"),
    path("meetings/<int:pk>/room/", views.meeting_room, name="meeting_room"),
    path("meetings/<int:pk>/end/", views.meeting_end, name="meeting_end"),
    path("meetings/<int:pk>/presence/<str:action>/", views.presence, name="presence"),
    path("meetings/<int:pk>/recording/upload/", views.recording_upload, name="recording_upload"),
    path("meetings/<int:pk>/recording/finish/", views.recording_finish, name="recording_finish"),
    path("meetings/<int:pk>/recording/", views.recording_file, name="recording_file"),
]
