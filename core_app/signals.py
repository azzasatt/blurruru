# core_app/signals.py (создайте новый файл)
from django.db.models.signals import post_save, m2m_changed
from django.dispatch import receiver
from django.contrib.auth.models import User
from .models import Notification, Post, Comment, Subscription
from django.db import transaction

# Уведомление о лайке
@receiver(m2m_changed, sender=Post.likes.through)
def create_like_notification(sender, instance, action, pk_set, **kwargs):
    if action == 'post_add':  # Когда кто-то лайкнул пост
        for user_id in pk_set:
            liker = User.objects.get(id=user_id)
            if liker != instance.user:  # Не создаем уведомление для собственного лайка
                Notification.objects.create(
                    recipient=instance.user,
                    sender=liker,
                    notification_type='like',
                    post=instance,
                    message=f'{liker.username} понравился ваш пост'
                )

# Уведомление о комментарии
@receiver(post_save, sender=Comment)
def create_comment_notification(sender, instance, created, **kwargs):
    # Проверяем, создан ли комментарий и не является ли автор комментария автором поста
    if created and instance.user != instance.post.user:  
        try:
            # Импортируем здесь, чтобы избежать циклического импорта
            from .models import Notification
            
            Notification.objects.create(
                recipient=instance.post.user,
                sender=instance.user,
                notification_type='comment',
                post=instance.post,
                comment=instance,
                message=f'{instance.user.username} прокомментировал(а) ваш пост'
            )
        except Exception as e:
            # Логируем ошибку, но не прерываем выполнение
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"Ошибка создания уведомления: {e}")

            
# Уведомление о подписке
@receiver(post_save, sender=Subscription)
def create_follow_notification(sender, instance, created, **kwargs):
    if created and instance.subscriber != instance.subscribed_to:  # Не создаем для самоподписки
        Notification.objects.create(
            recipient=instance.subscribed_to,
            sender=instance.subscriber,
            notification_type='follow',
            message=f'{instance.subscriber.username} подписался(ась) на вас'
        )

# Уведомление о упоминании в посте
@receiver(post_save, sender=Post)
def create_mention_notification(sender, instance, created, **kwargs):
    if created and instance.content:
        # Ищем упоминания @username в тексте поста
        import re
        mentions = re.findall(r'@(\w+)', instance.content)
        
        for username in mentions:
            try:
                mentioned_user = User.objects.get(username=username)
                if mentioned_user != instance.user:  # Не создаем для упоминания себя
                    Notification.objects.create(
                        recipient=mentioned_user,
                        sender=instance.user,
                        notification_type='mention',
                        post=instance,
                        message=f'{instance.user.username} упомянул(а) вас в посте'
                    )
            except User.DoesNotExist:
                pass

# Уведомление об ответе на комментарий
@receiver(post_save, sender=Comment)
def create_reply_notification(sender, instance, created, **kwargs):
    if created and instance.parent and instance.user != instance.parent.user:
        Notification.objects.create(
            recipient=instance.parent.user,
            sender=instance.user,
            notification_type='comment',
            post=instance.post,
            comment=instance,
            message=f'{instance.user.username} ответил(а) на ваш комментарий'
        )