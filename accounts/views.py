from django.contrib.auth import login
from django.shortcuts import redirect, render
from .forms import CustomUserCreationForm
from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.contrib import messages
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.utils import timezone


def register_view(request):
    if request.user.is_authenticated:
        return redirect("/")

    if request.method == "POST":
        form = CustomUserCreationForm(request.POST, files=request.FILES)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect("/")
    else:
        form = CustomUserCreationForm()

    return render(request, "accounts/register.html", {"form": form})



@login_required
def profile_view(request):
    user = request.user

    if request.method == "POST":
        user.first_name = request.POST.get("first_name", "").strip()
        user.last_name = request.POST.get("last_name", "").strip()
        user.email = request.POST.get("email", "").strip()
        user.phone = request.POST.get("phone", "").strip()

        if "avatar" in request.FILES:
            user.avatar = request.FILES["avatar"]

        user.save()
        messages.success(request, "Профиль маалыматтары ийгиликтүү сакталды!")
        return redirect("accounts:profile")

    return render(request, "accounts/profile.html", {"user": user})



User = get_user_model()


def campus_sidebar_stats(request):
    now = timezone.now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    online_threshold = now - timedelta(minutes=5)

    total_users = User.objects.count()
    today_users = User.objects.filter(date_joined__gte=today_start).count()
    active_users_count = User.objects.filter(is_active=True).count()
    active_percent = round((active_users_count / total_users) * 100) if total_users else 0

    active_users = (
        User.objects.filter(is_active=True)
        .order_by("-last_login", "-date_joined")[:15]
    )

    return {
        "active_users": active_users,
        "online_threshold": online_threshold,
        "stats_total_users": total_users,
        "stats_today_users": today_users,
        "stats_active_percent": active_percent,
    }



