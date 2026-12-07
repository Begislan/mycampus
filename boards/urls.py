from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="board_home"),
    path("join/", views.join, name="join"),
    path("boards/create/", views.create_board, name="create_board"),
    path("login/", auth_views.LoginView.as_view(template_name="registration/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("b/<str:code>/", views.board_view, name="board"),
    path("b/<str:code>/enter/", views.enter_board, name="enter_board"),
    path("b/<str:code>/qr.svg", views.qr_svg, name="qr"),
    path("b/<str:code>/api/state/", views.api_state, name="api_state"),
    path("b/<str:code>/api/cards/", views.api_cards, name="api_cards"),
    path("b/<str:code>/api/cards/<int:pk>/", views.api_card, name="api_card"),
    path("b/<str:code>/api/settings/", views.api_settings, name="api_settings"),
]
