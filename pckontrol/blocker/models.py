from django.db import models


class SystemConfig(models.Model):
    is_active = models.BooleanField(default=True, verbose_name="Sistem Aktif mi?")
    updated_at = models.DateTimeField(auto_now=True)

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class SiteRule(models.Model):
    RULE_TYPES = [
        ("whitelist", "İzinli (Temiz)"),
        ("blacklist", "Yasaklı (Oyun)"),
    ]
    pattern = models.CharField(max_length=255, unique=True)
    rule_type = models.CharField(max_length=10, choices=RULE_TYPES)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.pattern} ({self.get_rule_type_display()})"


class SiteSuggestion(models.Model):
    STATUS_CHOICES = [
        ("pending", "Bekliyor"),
        ("approved_blacklist", "Yasaklandı"),
        ("approved_whitelist", "İzin Verildi"),
        ("ignored", "Yoksayıldı"),
    ]
    domain_or_title = models.CharField(max_length=255)
    raw_title = models.CharField(max_length=500, blank=True)
    ai_decision_is_game = models.BooleanField(default=False)
    pc_name = models.CharField(max_length=100, default="Bilinmeyen PC")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]