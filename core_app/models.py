from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from django.urls import reverse
from django.db.models import Q
from django.contrib.postgres.search import SearchVector, SearchQuery, SearchRank
from django.contrib.postgres.search import TrigramSimilarity
from django.db.models.signals import post_save
from django.dispatch import receiver





class UserProfileManager(models.Manager):
    def search(self, query):
        if query:
            # Поиск по username, first_name, last_name, bio
            return self.filter(
                Q(user__username__icontains=query) |
                Q(user__first_name__icontains=query) |
                Q(user__last_name__icontains=query) |
                Q(bio__icontains=query)
            ).select_related('user').distinct()
        return self.none()

class CommunityManager(models.Manager):
    def search(self, query):
        if query:
            # Поиск по названию, описанию и тегам
            return self.filter(
                Q(name__icontains=query) |
                Q(description__icontains=query) |
                Q(short_description__icontains=query) |
                Q(tags__icontains=query)
            ).distinct()
        return self.none()


# Упрощенная модель - делаем только самое необходимое
class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    bio = models.TextField(max_length=500, blank=True)
    avatar = models.ImageField(upload_to='avatars/', default='default_avatar.png')
    location = models.CharField(max_length=100, blank=True)
    website = models.URLField(max_length=200, blank=True)
    birth_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_private = models.BooleanField(default=False)
    email_notifications = models.BooleanField(default=True)
    theme = models.CharField(max_length=20, default='dark', choices=[
        ('dark', 'Темная'),
        ('light', 'Светлая'),
    ])
    accent_color = models.CharField(max_length=7, default='#8a2be2')
    privacy_settings = models.JSONField(default=dict, blank=True)  # Для хранения настроек приватности
    objects = UserProfileManager()  # добавляем кастомный менеджер
    
    
    def __str__(self):
        return f'{self.user.username} Profile'


    def __str__(self):
        return f"Profile of {self.user.username}"

class BlockedUser(models.Model):
    blocker = models.ForeignKey(User, on_delete=models.CASCADE, related_name='blocked_users')
    blocked = models.ForeignKey(User, on_delete=models.CASCADE, related_name='blocked_by')
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        unique_together = ('blocker', 'blocked')


# Определяем POST_TYPE_CHOICES ДО использования в классе Post
POST_TYPE_CHOICES = [
    ('text', '📝 Текст'),
    ('photo', '📸 Фото'),
    ('quote', '💬 Цитата'),
    ('link', '🔗 Ссылка'),
    ('video', '🎥 Видео'),
]



class Post(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    title = models.CharField(max_length=200, blank=True)  # Убедитесь, что это поле есть
    post_type = models.CharField(max_length=20, choices=POST_TYPE_CHOICES, default='text')
    content = models.TextField()
    image = models.ImageField(upload_to='posts/', blank=True, null=True)
    author = models.CharField(max_length=200, blank=True)
    tags = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    likes = models.ManyToManyField(User, related_name='post_likes', blank=True)
    
    class Meta:
        ordering = ['-created_at']
    
    def __str__(self):
        return f'{self.title or "Без названия"} by {self.user.username}'

        
    @property
    def likes_count(self):
        return self.likes.count()
    
    def user_liked(self, user):
        return self.likes.filter(id=user.id).exists() if user.is_authenticated else False

class Comment(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='comments')
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['created_at']
    
    def __str__(self):
        return f'Comment by {self.user.username} on {self.post}'




# models.py - добавляем в конец
class Community(models.Model):
    PRIVACY_CHOICES = [
        ('public', 'Открытое'),
        ('private', 'Закрытое'),
    ]
    MEMBERSHIP_CHOICES = [
        ('open', 'Кто угодно'),
        ('approval', 'Только по одобрению'),
    ]
    
    name = models.CharField(max_length=100, unique=True, verbose_name="Название сообщества")
    slug = models.SlugField(max_length=100, unique=True, verbose_name="URL-адрес")
    description = models.TextField(max_length=500, verbose_name="Описание")
    short_description = models.CharField(max_length=150, blank=True, verbose_name="Краткое описание")
    creator = models.ForeignKey(User, on_delete=models.CASCADE, related_name='created_communities')
    objects = CommunityManager()  # добавляем кастомный менеджер
    
    # Внешний вид
    avatar = models.ImageField(upload_to='communities/avatars/', blank=True, null=True, verbose_name="Аватар")
    banner = models.ImageField(upload_to='communities/banners/', blank=True, null=True, verbose_name="Баннер")
    avatar_color = models.CharField(max_length=7, default='#6E8BAA', verbose_name="Цвет аватара")
    banner_color = models.CharField(max_length=7, default='#4A76A8', verbose_name="Цвет баннера")
    
    # Настройки
    tags = models.CharField(max_length=200, blank=True, verbose_name="Теги (через запятую)")
    rules = models.TextField(max_length=1000, blank=True, verbose_name="Правила сообщества")
    additional_rules = models.TextField(max_length=1000, blank=True, verbose_name="Дополнительные правила")
    
    privacy = models.CharField(max_length=20, choices=PRIVACY_CHOICES, default='public', verbose_name="Конфиденциальность")
    membership = models.CharField(max_length=20, choices=MEMBERSHIP_CHOICES, default='open', verbose_name="Членство")
    
    # Статистика
    member_count = models.PositiveIntegerField(default=0)
    post_count = models.PositiveIntegerField(default=0)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = "Сообщество"
        verbose_name_plural = "Сообщества"
        ordering = ['-created_at']
    
    def __str__(self):
        return self.name
    
    def save(self, *args, **kwargs):
        if not self.slug:
            from django.utils.text import slugify
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)
    
    def get_tags_list(self):
        return [tag.strip() for tag in self.tags.split(',') if tag.strip()]
    
    def get_rules_list(self):
        rules_list = []
        if self.rules:
            rules_list.extend([rule.strip() for rule in self.rules.split('\n') if rule.strip()])
        if self.additional_rules:
            rules_list.extend([rule.strip() for rule in self.additional_rules.split('\n') if rule.strip()])
        return rules_list

class CommunityMember(models.Model):
    ROLE_CHOICES = [
        ('member', 'Участник'),
        ('moderator', 'Модератор'),
        ('admin', 'Администратор'),
        ('creator', 'Создатель'),
    ]
    STATUS_CHOICES = [
        ('active', 'Активный'),
        ('pending', 'Ожидает одобрения'),
        ('banned', 'Заблокирован'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='community_memberships')
    community = models.ForeignKey(Community, on_delete=models.CASCADE, related_name='memberships')
    
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='member')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    notifications = models.BooleanField(default=True, verbose_name="Получать уведомления")
    
    joined_at = models.DateTimeField(auto_now_add=True)
    last_seen = models.DateTimeField(auto_now=True)
    
    class Meta:
        unique_together = ('user', 'community')
        verbose_name = "Участник сообщества"
        verbose_name_plural = "Участники сообществ"
    
    def __str__(self):
        return f"{self.user.username} в {self.community.name}"

class CommunityPost(models.Model):
    POST_TYPES = [
        ('text', 'Текст'),
        ('image', 'Изображение'),
        ('quote', 'Цитата'),
        ('link', 'Ссылка'),
        ('audio', 'Аудио'),
        ('video', 'Видео'),
    ]
    
    community = models.ForeignKey(Community, on_delete=models.CASCADE, related_name='community_posts')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='community_posts')
    
    content = models.TextField(verbose_name="Содержание")
    post_type = models.CharField(max_length=20, choices=POST_TYPES, default='text')
    image = models.ImageField(upload_to='communities/posts/images/', blank=True, null=True)
    link = models.URLField(blank=True, verbose_name="Ссылка")
    author = models.CharField(max_length=100, blank=True, verbose_name="Автор (для цитат)")
    
    # Взаимодействия
    likes = models.ManyToManyField(User, related_name='liked_community_posts', blank=True)
    comments_count = models.PositiveIntegerField(default=0)
    shares_count = models.PositiveIntegerField(default=0)
    
    is_pinned = models.BooleanField(default=False, verbose_name="Закрепить")
    is_nsfw = models.BooleanField(default=False, verbose_name="NSFW")
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = "Пост сообщества"
        verbose_name_plural = "Посты сообществ"
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.user.username}: {self.content[:50]}..."
    
    @property
    def like_count(self):
        return self.likes.count()











# Добавляем в models.py

class Subscription(models.Model):
    """Модель подписки пользователя на другого пользователя"""
    subscriber = models.ForeignKey(User, on_delete=models.CASCADE, related_name='subscriptions')
    subscribed_to = models.ForeignKey(User, on_delete=models.CASCADE, related_name='subscribers')
    created_at = models.DateTimeField(auto_now_add=True)
    notifications = models.BooleanField(default=True)  # Получать уведомления
    
    class Meta:
        unique_together = ('subscriber', 'subscribed_to')
        ordering = ['-created_at']
        verbose_name = 'Подписка'
        verbose_name_plural = 'Подписки'
    
    def __str__(self):
        return f'{self.subscriber} подписан на {self.subscribed_to}'

# Добавляем метод в модель User для получения ленты
from django.db.models import Q

class UserManager(models.Manager):
    def get_feed_for_user(self, user):
        """Получить ленту постов для пользователя"""
        # Получаем всех, на кого подписан пользователь
        subscriptions = Subscription.objects.filter(subscriber=user).values_list('subscribed_to', flat=True)
        
        # Получаем посты от подписок + собственные посты
        feed_posts = Post.objects.filter(
            Q(user__in=subscriptions) | Q(user=user)
        ).select_related(
            'user', 'user__profile'
        ).prefetch_related(
            'likes', 'comments'
        ).order_by('-created_at')
        
        return feed_posts
    
    def get_subscription_stats(self, user):
        """Получить статистику подписок"""
        return {
            'subscriptions_count': Subscription.objects.filter(subscriber=user).count(),
            'subscribers_count': Subscription.objects.filter(subscribed_to=user).count(),
            'mutual_count': Subscription.objects.filter(
                subscriber=user,
                subscribed_to__in=Subscription.objects.filter(subscriber=user).values('subscribed_to')
            ).count()
        }

# Добавляем менеджер к User (если еще нет)
User.add_to_class('objects', UserManager())

# Добавляем методы в модель Post
class PostManager(models.Manager):
    def get_with_interactions(self, user):
        """Получить посты с информацией о взаимодействиях пользователя"""
        posts = self.select_related('user', 'user__profile')
        
        if user.is_authenticated:
            # Аннотируем, лайкнул ли пользователь пост
            from django.db.models import Exists, OuterRef
            liked_subquery = user.post_likes.filter(id=OuterRef('id'))
            posts = posts.annotate(user_liked=Exists(liked_subquery))
        
        return posts

Post.add_to_class('objects', PostManager())



# core_app/models.py

class Notification(models.Model):
    NOTIFICATION_TYPES = (
        ('like', 'Лайк'),
        ('comment', 'Комментарий'),
        ('follow', 'Подписка'),
        ('repost', 'Репост'),
        ('mention', 'Упоминание'),
        ('system', 'Системное'),
    )
    
    recipient = models.ForeignKey(
        User, 
        on_delete=models.CASCADE,
        related_name='notifications',
        verbose_name='Получатель'
    )
    sender = models.ForeignKey(
        User, 
        on_delete=models.CASCADE,
        related_name='sent_notifications',
        verbose_name='Отправитель',
        null=True,
        blank=True
    )
    notification_type = models.CharField(
        max_length=20,
        choices=NOTIFICATION_TYPES,
        verbose_name='Тип уведомления'
    )
    message = models.TextField(
        verbose_name='Сообщение',
        blank=True,
        null=True
    )
    post = models.ForeignKey(
        'Post',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        verbose_name='Пост'
    )
    comment = models.ForeignKey(
        'Comment',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        verbose_name='Комментарий'
    )
    read = models.BooleanField(
        default=False,
        verbose_name='Прочитано'
    )
    created_at = models.DateTimeField(
        default=timezone.now,
        verbose_name='Дата создания'
    )
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Уведомление'
        verbose_name_plural = 'Уведомления'
    
    def __str__(self):
        return f'{self.get_notification_type_display()} для {self.recipient.username}'
    
    @property
    def is_unread(self):
        return not self.read