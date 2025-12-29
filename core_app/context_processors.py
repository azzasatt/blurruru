# core_app/context_processors.py (создайте новый файл)
from .models import Notification

def notifications_context(request):
    """Добавляет счетчик уведомлений в контекст всех шаблонов"""
    context = {}
    
    if request.user.is_authenticated:
        try:
            unread_count = Notification.objects.filter(
                recipient=request.user,
                read=False
            ).count()
            context['unread_notifications_count'] = unread_count
        except:
            context['unread_notifications_count'] = 0
    else:
        context['unread_notifications_count'] = 0
    
    return context