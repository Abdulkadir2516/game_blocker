import json
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from .models import SystemConfig, SiteRule, SiteSuggestion


# ==================== WEB PANELİ ====================

def dashboard(request):
    config = SystemConfig.get_solo()
    whitelist = SiteRule.objects.filter(rule_type="whitelist")
    blacklist = SiteRule.objects.filter(rule_type="blacklist")
    suggestions = SiteSuggestion.objects.filter(status="pending")

    return render(request, "blocker/dashboard.html", {
        "config": config,
        "whitelist": whitelist,
        "blacklist": blacklist,
        "suggestions": suggestions,
    })


def toggle_system(request):
    if request.method == "POST":
        config = SystemConfig.get_solo()
        config.is_active = not config.is_active
        config.save()
    return redirect("dashboard")


def add_rule(request):
    if request.method == "POST":
        pattern = request.POST.get("pattern", "").strip().lower()
        rule_type = request.POST.get("rule_type")
        if pattern and rule_type in ("whitelist", "blacklist"):
            SiteRule.objects.update_or_create(
                pattern=pattern,
                defaults={"rule_type": rule_type},
            )
    return redirect("dashboard")


def delete_rule(request, rule_id):
    if request.method == "POST":
        get_object_or_404(SiteRule, id=rule_id).delete()
    return redirect("dashboard")


def handle_suggestion(request, suggestion_id, action):
    if request.method == "POST":
        suggestion = get_object_or_404(SiteSuggestion, id=suggestion_id)
        pattern = suggestion.domain_or_title.strip().lower()

        if action == "blacklist":
            SiteRule.objects.update_or_create(pattern=pattern, defaults={"rule_type": "blacklist"})
            suggestion.status = "approved_blacklist"
        elif action == "whitelist":
            SiteRule.objects.update_or_create(pattern=pattern, defaults={"rule_type": "whitelist"})
            suggestion.status = "approved_whitelist"
        elif action == "ignore":
            suggestion.status = "ignored"

        suggestion.save()
    return redirect("dashboard")


# ==================== ÖĞRENCİ PC UÇ NOKTALARI ====================

def get_config(request):
    """Öğrenci PC'ler aktif/pasif durumunu ve güncel listeleri buradan çeker."""
    config = SystemConfig.get_solo()
    whitelist = list(SiteRule.objects.filter(rule_type="whitelist").values_list("pattern", flat=True))
    blacklist = list(SiteRule.objects.filter(rule_type="blacklist").values_list("pattern", flat=True))

    return JsonResponse({
        "is_active": config.is_active,
        "whitelist": whitelist,
        "blacklist": blacklist,
    })


@csrf_exempt
def report_suggestion(request):
    """Öğrenci PC'de listede olmayan ve AI'a sorulan siteler buraya öneri olarak düşer."""
    if request.method != "POST":
        return JsonResponse({"error": "Sadece POST"}, status=405)

    try:
        data = json.loads(request.body)
        domain_or_title = data.get("domain", "").strip().lower()
        raw_title = data.get("raw_title", "").strip()
        ai_is_game = bool(data.get("ai_is_game", False))
        pc_name = data.get("pc_name", "Bilinmeyen PC")

        if not domain_or_title:
            return JsonResponse({"error": "Domain boş"}, status=400)

        already_in_rules = SiteRule.objects.filter(pattern=domain_or_title).exists()
        already_pending = SiteSuggestion.objects.filter(
            domain_or_title=domain_or_title, status="pending"
        ).exists()

        if not already_in_rules and not already_pending:
            SiteSuggestion.objects.create(
                domain_or_title=domain_or_title,
                raw_title=raw_title,
                ai_decision_is_game=ai_is_game,
                pc_name=pc_name,
            )

        return JsonResponse({"status": "ok"})
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=400)