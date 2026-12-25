from django.contrib import admin
from django.urls import path
from blocker import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", views.dashboard, name="dashboard"),
    path("toggle/", views.toggle_system, name="toggle_system"),
    path("rule/add/", views.add_rule, name="add_rule"),
    path("rule/delete/<int:rule_id>/", views.delete_rule, name="delete_rule"),
    path("suggestion/<int:suggestion_id>/<str:action>/", views.handle_suggestion, name="handle_suggestion"),

    # Öğrenci bilgisayarlarının istek atacağı adresler
    path("config/", views.get_config, name="get_config"),
    path("report/", views.report_suggestion, name="report_suggestion"),
]