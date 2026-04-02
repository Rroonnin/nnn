from django.contrib import admin
from django.contrib.auth.models import User
from django.contrib.auth.admin import UserAdmin
from .models import UserProfile

class UserProfileInline(admin.StackedInline):
    model = UserProfile
    can_delete = False
    verbose_name_plural = 'Profile'

class CustomUserAdmin(UserAdmin):
    inlines = [UserProfileInline]
    list_display = UserAdmin.list_display + ('group_list',)

    @admin.display(description='Group')
    def group_list(self, obj):
        return ', '.join(obj.groups.values_list('name', flat=True)) or '-'

# Unregister bawaan User
admin.site.unregister(User)

# Register ulang pake custom admin
admin.site.register(User, CustomUserAdmin)