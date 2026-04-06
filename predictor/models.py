from django.db import models
from django.utils import timezone

class PredictionHistory(models.Model):
    RISK_LEVELS = [
        ('Low', 'Low'),
        ('Moderate', 'Moderate'),
        ('High', 'High'),
    ]

    symptoms = models.TextField(help_text="Comma-separated list of symptoms")
    predicted_disease = models.CharField(max_length=200)
    confidence = models.FloatField()
    risk_level = models.CharField(max_length=10, choices=RISK_LEVELS)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.predicted_disease} ({self.created_at.strftime('%Y-%m-%d %H:%M')})"
        
    def symptoms_list(self):
        return [s.replace('_', ' ').capitalize() for s in self.symptoms.split(',')]
