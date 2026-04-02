from django.db import models
from django.contrib.auth import get_user_model

User = get_user_model()

class Broadcast(models.Model):
    title           = models.CharField(max_length=200)
    description     = models.TextField()
    attachment      = models.ImageField(upload_to='lampiran_broadcast', blank=True, null=True)
    day_active      = models.SmallIntegerField()
    
    STATUS_LIST         = (
        ('active', 'Aktif'),
        ('unactive', 'Tidak Aktif'),
    )
    status          = models.CharField(max_length=30, choices=STATUS_LIST, default='active')

    created_at      = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.title} - {self.get_status_display()}"