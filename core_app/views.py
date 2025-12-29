from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib import messages
from django.contrib.auth.models import User
from .models import Post, Profile, Comment
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_exempt
import json
from django.contrib.auth import update_session_auth_hash
from .forms import ProfileForm, SecurityForm, PrivacyForm
from .models import Post, Profile, Comment, Subscription, BlockedUser, Community, CommunityPost
from .forms import CustomUserCreationForm, PostForm, CommentForm, ProfileUpdateForm, CustomPasswordChangeForm
from django.http import JsonResponse, HttpResponseForbidden
from django.db.models import Count
from .forms import SearchForm
from django.db.models import Count, Q
from django.core.paginator import Paginator
from datetime import datetime, timedelta
from .models import Notification
from .forms import (
    CommunityCreateForm, CommunityPostForm, 
    CommunitySettingsForm, CommunityJoinRequestForm
)
from .models import Community, CommunityMember, CommunityPost

# ==================== ОСНОВНЫЕ VIEWS ====================

# 1. VIEW ДЛЯ ГЛАВНОЙ СТРАНИЦЫ (ЛЕНТА)
def home(request):
    """Главная страница - лента постов"""
    posts = Post.objects.all().order_by('-created_at')[:20]
    
    if request.user.is_authenticated:
        quick_form = PostForm()
    else:
        quick_form = None
    
    context = {
        'posts': posts,
        'quick_form': quick_form,
    }
    return render(request, 'home.html', context)  # ← ИСПРАВЛЕНО

# 2. VIEW ДЛЯ РЕГИСТРАЦИИ
def register_view(request):
    if request.user.is_authenticated:
        return redirect('home')
    
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, 'Регистрация успешна!')
            return redirect('home')
    else:
        form = CustomUserCreationForm()
    
    return render(request, 'register.html', {'form': form})  # ← ИСПРАВЛЕНО


# 3. VIEW ДЛЯ ЛОГИНА
def login_view(request):
    if request.user.is_authenticated:
        return redirect('home')
    
    # Создаем пустую форму для GET запроса (чтобы не ломать шаблон)
    form = None
    
    if request.method == 'POST':
        # Получаем данные из POST напрямую
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        
        # Проверяем заполненность полей
        if not username or not password:
            messages.error(request, 'Заполните все поля')
            return render(request, 'login.html')
        
        # Ищем пользователя
        user = None
        try:
            # Сначала по username
            user = User.objects.get(username=username)
        except User.DoesNotExist:
            try:
                # Потом по email
                user = User.objects.get(email=username)
            except User.DoesNotExist:
                user = None
        
        # Авторизуем
        if user is not None and user.check_password(password):
            login(request, user)
            messages.success(request, f'Добро пожаловать, {user.username}!')
            return redirect('home')
        else:
            messages.error(request, 'Неверное имя пользователя или пароль')
    
    return render(request, 'login.html', {'form': form})




# 4. VIEW ДЛЯ ЛОГАУТА
@login_required
def logout_view(request):
    logout(request)
    messages.info(request, 'Вы вышли из аккаунта')
    return redirect('home')

# 5. VIEW ДЛЯ СОЗДАНИЯ ПОСТА
@login_required
def create_post(request):
    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES)
        if form.is_valid():
            post = form.save(commit=False)
            post.user = request.user
            post.save()
            messages.success(request, 'Пост опубликован!')
            return redirect('home')
    else:
        form = PostForm()
    
    return render(request, 'create_post.html', {'form': form})  # ← ИСПРАВЛЕНО

# 6. VIEW ДЛЯ ПРОСМОТРА ПОСТА
def post_detail(request, pk):
    post = get_object_or_404(Post, pk=pk)
    comments = post.comments.all().order_by('created_at')
    
    if request.method == 'POST' and request.user.is_authenticated:
        comment_form = CommentForm(request.POST)
        if comment_form.is_valid():
            comment = comment_form.save(commit=False)
            comment.post = post
            comment.user = request.user
            comment.save()
            return redirect('post_detail', pk=post.pk)
    else:
        comment_form = CommentForm()
    
    context = {
        'post': post,
        'comments': comments,
        'comment_form': comment_form,
    }
    return render(request, 'post_detail.html', context)  # ← ИСПРАВЛЕНО

# 7. VIEW ДЛЯ ПРОФИЛЯ ПОЛЬЗОВАТЕЛЯ
def profile_view(request, username):
    profile_user = get_object_or_404(User, username=username)
    profile, created = Profile.objects.get_or_create(user=profile_user)
    user_posts = Post.objects.filter(user=profile_user).order_by('-created_at')
    
    context = {
        'profile_user': profile_user,  # ← Ключевая строка!
        'profile': profile,
        'posts': user_posts,
    }
    return render(request, 'profile.html', context)

# 8. VIEW ДЛЯ ЛАЙКОВ
@login_required
def like_post(request, pk):
    post = get_object_or_404(Post, pk=pk)
    
    if request.user in post.likes.all():
        post.likes.remove(request.user)
    else:
        post.likes.add(request.user)
    
    return redirect(request.META.get('HTTP_REFERER', 'home'))

# ==================== ДОПОЛНИТЕЛЬНЫЕ VIEWS ====================

# 10. VIEW ДЛЯ УДАЛЕНИЯ ПОСТА
@login_required
def delete_post(request, pk):
    post = get_object_or_404(Post, pk=pk, user=request.user)
    
    if request.method == 'POST':
        post.delete()
        messages.success(request, 'Пост удален!')
        return redirect('home')
    
    return render(request, 'delete_post.html', {'post': post})  # ← ИСПРАВЛЕНО

# 11. VIEW ДЛЯ РЕДАКТИРОВАНИЯ ПРОФИЛЯ


@login_required
def edit_post(request, pk):
    post = get_object_or_404(Post, pk=pk)
    
    # Проверяем, что пользователь - автор поста
    if post.user != request.user:
        return HttpResponseForbidden("Вы не можете редактировать этот пост")
    
    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES, instance=post)
        if form.is_valid():
            # Получаем данные формы
            title = request.POST.get('title', '').strip()
            tags_input = request.POST.get('tags_input', '').strip()
            
            # Сохраняем пост
            updated_post = form.save(commit=False)
            
            # Обновляем title если он был изменен
            if title:
                updated_post.title = title
            elif not updated_post.title and updated_post.content:
                # Автоматически создаем заголовок из контента
                updated_post.title = updated_post.content[:50] + '...' if len(updated_post.content) > 50 else updated_post.content
            
            # Обновляем теги
            if tags_input:
                updated_post.tags = tags_input
            
            # Сохраняем пост
            updated_post.save()
            
            messages.success(request, 'Пост успешно обновлен!')
            return redirect('post_detail', pk=post.pk)
    else:
        # Инициализируем форму с данными поста
        initial_data = {
            'content': post.content,
            'image': post.image,
            'author': post.author,
            'post_type': post.post_type,
        }
        form = PostForm(instance=post, initial=initial_data)
    
    return render(request, 'core_app/edit_post.html', {
        'form': form,
        'post': post
    })

# ==================== ВСЕ ОСТАЛЬНЫЕ VIEWS ====================

def explore(request):
    return render(request, 'explore.html')  # ← ИСПРАВЛЕНО

def search(request):
    query = request.GET.get('q', '')
    context = {'query': query}
    return render(request, 'search.html', context)  # ← ИСПРАВЛЕНО

@login_required
def subscriptions_view(request):
    return render(request, 'subscriptions.html')  # ← ИСПРАВЛЕНО

@login_required
def settings_view(request):
    return render(request, 'settings.html')  # ← ИСПРАВЛЕНО

@login_required
def messages_view(request):
    return render(request, 'messages.html')  # ← ИСПРАВЛЕНО

@login_required
def conversation_view(request, user_id):
    context = {'user_id': user_id}
    return render(request, 'conversation.html', context)  # ← ИСПРАВЛЕНО

@login_required
def notifications_view(request):
    return render(request, 'notifications.html')  # ← ИСПРАВЛЕНО

def tags_view(request):
    return render(request, 'tags.html')  # ← ИСПРАВЛЕНО

def tag_detail(request, tag_name):
    context = {'tag_name': tag_name}
    return render(request, 'tag_detail.html', context)  # ← ИСПРАВЛЕНО

def blogs_view(request):
    return render(request, 'blogs.html')  # ← ИСПРАВЛЕНО

def blog_detail(request, slug):
    context = {'slug': slug}
    return render(request, 'blog_detail.html', context)  # ← ИСПРАВЛЕНО

def add_comment(request, pk):
    if request.method == 'POST' and request.user.is_authenticated:
        post = get_object_or_404(Post, pk=pk)
        form = CommentForm(request.POST)
        if form.is_valid():
            comment = form.save(commit=False)
            comment.post = post
            comment.user = request.user
            comment.save()
            messages.success(request, 'Комментарий добавлен')
    return redirect('post_detail', pk=pk)

def delete_comment(request, pk):
    if request.method == 'POST' and request.user.is_authenticated:
        comment = get_object_or_404(Comment, pk=pk, user=request.user)
        post_pk = comment.post.pk
        comment.delete()
        messages.success(request, 'Комментарий удален')
        return redirect('post_detail', pk=post_pk)
    return redirect('home')

def test_page(request):
    return render(request, 'test.html', {  # ← ИСПРАВЛЕНО
        'user': request.user,
        'is_authenticated': request.user.is_authenticated
    })







@login_required
@require_POST
def like_post(request, pk):
    post = get_object_or_404(Post, pk=pk)
    
    if post.likes.filter(id=request.user.id).exists():
        post.likes.remove(request.user)
        liked = False
    else:
        post.likes.add(request.user)
        liked = True
    
    # Возвращаем JSON ответ
    return JsonResponse({
        'liked': liked,
        'likes_count': post.likes.count()
    })



@login_required
def add_comment(request, pk):
    post = get_object_or_404(Post, pk=pk)
    
    if request.method == 'POST':
        form = CommentForm(request.POST)
        if form.is_valid():
            comment = form.save(commit=False)
            comment.post = post
            comment.user = request.user
            comment.save()
            messages.success(request, 'Комментарий добавлен!')
            return redirect('post_detail', pk=post.pk)
        else:
            # Если форма невалидна, показываем ошибки
            for error in form.errors.values():
                messages.error(request, error)
    
    return redirect('post_detail', pk=post.pk)


# ... другие функции ...
@login_required
def edit_post(request, pk):
    post = get_object_or_404(Post, pk=pk)
    
    # Проверяем, что пользователь - автор поста
    if post.user != request.user:
        return HttpResponseForbidden("Вы не можете редактировать этот пост")
    
    if request.method == 'POST':
        form = PostForm(request.POST, request.FILES, instance=post)
        if form.is_valid():
            # Получаем дополнительные данные из формы
            post = form.save(commit=False)
            
            # Обновляем title
            title = request.POST.get('title', '').strip()
            if title:
                post.title = title
            
            # Обновляем теги
            tags = request.POST.get('tags', '').strip()
            if tags:
                post.tags = tags
            
            # Удаляем изображение если отмечено
            if request.POST.get('remove_image'):
                post.image.delete(save=False)
                post.image = None
            
            post.save()
            messages.success(request, 'Пост успешно обновлен!')
            return redirect('post_detail', pk=post.pk)
    else:
        form = PostForm(instance=post)
    
    return render(request, 'edit_post.html', {
        'form': form,
        'post': post
    })




@login_required
def edit_profile(request, username):
    user = get_object_or_404(User, username=username)
    if request.user != user:
        return HttpResponseForbidden("Вы не можете редактировать этот профиль")
    
    profile, created = Profile.objects.get_or_create(user=user)

    if request.method == 'POST':
        form = ProfileUpdateForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, 'Профиль обновлен!')
            return redirect('profile', username=user.username)
    else:
        form = ProfileUpdateForm(instance=profile)

    return render(request, 'edit_profile.html', {
        'form': form, 
        'profile': profile,
        'profile_user': user  # ← ДОБАВЬТЕ ЭТУ СТРОКУ
    })




@login_required
def settings_view(request):
    """Основная страница настроек"""
    user = request.user
    
    # Получаем или создаем профиль
    try:
        profile = Profile.objects.get(user=user)
    except Profile.DoesNotExist:
        profile = Profile.objects.create(user=user)
    
   
    followers_count = Subscription.objects.filter(subscribed_to=user).count()
    following_count = Subscription.objects.filter(subscriber=user).count()
    blocked_count = BlockedUser.objects.filter(blocker=user).count()
    
    # Получаем посты пользователя
    try:
        drafts_count = Post.objects.filter(user=user, status='draft').count()
        posts_count = Post.objects.filter(user=user).exclude(status='draft').count()
        recent_posts = Post.objects.filter(user=user).order_by('-created_at')[:5]
    except:
        drafts_count = 0
        posts_count = 0
        recent_posts = []


    
    # Получаем посты пользователя - исправленная версия
    try:
        # Используем правильное имя связи из модели Post
        drafts_count = Post.objects.filter(user=user, status='draft').count()
        posts_count = Post.objects.filter(user=user).exclude(status='draft').count()
        
        # Получаем последние посты для отображения
        recent_posts = Post.objects.filter(user=user).order_by('-created_at')[:5]
    except:
        drafts_count = 0
        posts_count = 0
        recent_posts = []
    
    
    followers = Subscription.objects.filter(subscribed_to=user).select_related('subscriber', 'subscriber__profile')[:10]
    following = Subscription.objects.filter(subscriber=user).select_related('subscribed_to', 'subscribed_to__profile')[:10]
    blocked_users = BlockedUser.objects.filter(blocker=user).select_related('blocked', 'blocked__profile')[:10]

    # Инициализация форм
    profile_form = ProfileUpdateForm(instance=profile, initial={
        'username': user.username,
        'first_name': user.first_name,
        'last_name': user.last_name,
        'email': user.email
    })
    password_form = CustomPasswordChangeForm(user=user)
    
    # Обработка POST запросов
    if request.method == 'POST':
        action = request.POST.get('action')
        
        if action == 'update_profile':
            # Обновление профиля
            username = request.POST.get('username', '').strip()
            email = request.POST.get('email', '').strip()
            first_name = request.POST.get('first_name', '').strip()
            last_name = request.POST.get('last_name', '').strip()
            bio = request.POST.get('bio', '').strip()
            location = request.POST.get('location', '').strip()
            website = request.POST.get('website', '').strip()
            birth_date = request.POST.get('birth_date', '').strip()
            
            # Обновляем пользователя
            if username and username != user.username:
                if User.objects.filter(username=username).exclude(id=user.id).exists():
                    messages.error(request, 'Это имя пользователя уже занято')
                else:
                    user.username = username
            
            if email and email != user.email:
                if User.objects.filter(email=email).exclude(id=user.id).exists():
                    messages.error(request, 'Этот email уже используется')
                else:
                    user.email = email
            
            user.first_name = first_name
            user.last_name = last_name
            user.save()
            
            # Обновляем профиль
            profile.bio = bio
            profile.location = location
            
            if website:
                if website.startswith(('http://', 'https://')):
                    profile.website = website
                else:
                    profile.website = f'https://{website}'
            else:
                profile.website = ''
            
            if birth_date:
                try:
                    profile.birth_date = datetime.strptime(birth_date, '%Y-%m-%d').date()
                except:
                    pass
            
            # Обработка аватара
            if 'avatar' in request.FILES:
                avatar = request.FILES['avatar']
                if avatar.size > 5 * 1024 * 1024:
                    messages.error(request, 'Файл слишком большой (максимум 5MB)')
                else:
                    allowed_types = ['image/jpeg', 'image/png', 'image/gif', 'image/webp']
                    if avatar.content_type not in allowed_types:
                        messages.error(request, 'Разрешены только файлы JPEG, PNG, GIF или WebP')
                    else:
                        profile.avatar = avatar
            
            profile.save()
            messages.success(request, 'Профиль успешно обновлен!')
            return redirect('settings')
        
        elif action == 'update_security':
            # Смена пароля
            current_password = request.POST.get('current_password', '')
            new_password = request.POST.get('new_password', '')
            confirm_password = request.POST.get('confirm_password', '')
            
            if not user.check_password(current_password):
                messages.error(request, 'Неверный текущий пароль')
            elif new_password != confirm_password:
                messages.error(request, 'Пароли не совпадают')
            elif len(new_password) < 8:
                messages.error(request, 'Пароль должен содержать минимум 8 символов')
            else:
                user.set_password(new_password)
                user.save()
                update_session_auth_hash(request, user)
                messages.success(request, 'Пароль успешно изменен!')
            
            return redirect('settings')
        
        elif action == 'update_privacy':
            # Настройки приватности
            privacy_settings = {
                'post_visibility': request.POST.get('post_visibility', 'public'),
                'allow_follow': request.POST.get('allow_follow', 'everyone'),
                'show_online': request.POST.get('show_online') == 'on',
                'allow_tags': request.POST.get('allow_tags') == 'on',
                'allow_messages': request.POST.get('allow_messages') == 'on',
                'filtered_tags': [tag.strip() for tag in request.POST.get('filtered_tags', '').split(',') if tag.strip()],
            }
            profile.privacy_settings = privacy_settings
            profile.save()
            messages.success(request, 'Настройки приватности обновлены!')
            return redirect('settings')
        
        elif action == 'update_theme':
            # Смена темы
            theme = request.POST.get('theme', 'dark')
            profile.theme = 'light' if theme == 'light' else 'dark'
            profile.save()
            messages.success(request, 'Тема оформления изменена!')
            return redirect('settings')
        
        elif action == 'block_user':
            # Блокировка пользователя
            try:
                user_id = request.POST.get('user_id')
                user_to_block = User.objects.get(id=user_id)
                
                if user_to_block == user:
                    messages.error(request, 'Нельзя заблокировать самого себя')
                else:
                    BlockedUser.objects.get_or_create(
                        blocker=user,
                        blocked=user_to_block
                    )
                    messages.success(request, f'Пользователь {user_to_block.username} заблокирован')
            except User.DoesNotExist:
                messages.error(request, 'Пользователь не найден')
            except Exception as e:
                messages.error(request, f'Ошибка: {str(e)}')
            
            return redirect('settings')
        
        elif action == 'unblock_user':
            # Разблокировка пользователя
            try:
                user_id = request.POST.get('user_id')
                BlockedUser.objects.filter(
                    blocker=user,
                    blocked_id=user_id
                ).delete()
                messages.success(request, 'Пользователь разблокирован')
            except Exception as e:
                messages.error(request, f'Ошибка: {str(e)}')
            
            return redirect('settings')
    
    # Контекст для шаблона
    context = {
        'user': user,
        'profile': profile,
        'profile_form': profile_form,
        'password_form': password_form,
        'followers': followers,
        'following': following,
        'followers_count': followers_count,
        'following_count': following_count,
        'blocked_users': blocked_users,
        'blocked_count': blocked_count,
        'recent_posts': recent_posts,
        'drafts_count': drafts_count,
        'posts_count': posts_count,
    }
    
    return render(request, 'settings.html', context)





# views.py - добавляем новые функции
# ==================== СООБЩЕСТВА ====================
from django.db.models import Q
from django.shortcuts import render
from django.contrib.auth.models import User
from .models import Community, Profile, CommunityPost
from .forms import SearchForm

def search(request):
    """Поиск пользователей и сообществ"""
    form = SearchForm(request.GET or None)
    query = ''
    search_type = 'all'
    users = []
    communities = []
    posts = []
    
    if form.is_valid():
        query = form.cleaned_data['query']
        search_type = form.cleaned_data['search_type']
        
        if query:
            # Ищем пользователей (по имени пользователя, имени, фамилии)
            if search_type in ['all', 'users']:
                users = User.objects.filter(
                    Q(username__icontains=query) |
                    Q(first_name__icontains=query) |
                    Q(last_name__icontains=query)
                ).select_related('profile')[:20]
            
            # Ищем сообщества (по названию, описанию, тегам)
            if search_type in ['all', 'communities']:
                communities = Community.objects.filter(
                    Q(name__icontains=query) |
                    Q(description__icontains=query) |
                    Q(short_description__icontains=query) |
                    Q(tags__icontains=query)
                )[:20]
            
            # Ищем посты (опционально)
            if search_type in ['all', 'posts']:
                posts = CommunityPost.objects.filter(
                    Q(content__icontains=query) |
                    Q(author__icontains=query)
                ).select_related('user', 'community')[:20]
    
    # Получаем профили для пользователей
    user_profiles = []
    for user in users:
        try:
            profile = user.profile
            # Добавляем количество подписчиков
            profile.followers_count = Subscription.objects.filter(subscribed_to=user).count()
            user_profiles.append(profile)
        except Profile.DoesNotExist:
            # Создаем профиль если его нет
            profile = Profile.objects.create(user=user)
            profile.followers_count = 0
            user_profiles.append(profile)
    
    context = {
        'form': form,
        'query': query,
        'search_type': search_type,
        'users': user_profiles,  # Передаем профили вместо пользователей
        'communities': communities,
        'posts': posts,
        'users_count': len(user_profiles),
        'communities_count': len(communities),
        'posts_count': len(posts),
        'total_results': len(user_profiles) + len(communities) + len(posts)
    }
    
    return render(request, 'search.html', context)








from django.shortcuts import render
from django.db.models import Q
from django.contrib.auth.models import User
from .models import Profile, Community

def search(request):
    """Поиск пользователей и сообществ"""
    query = request.GET.get('q', '').strip()
    search_type = request.GET.get('search_type', 'all')
    
    users = []
    communities = []
    
    if query:
        # Поиск пользователей
        if search_type in ['all', 'users']:
            user_list = User.objects.filter(
                Q(username__icontains=query) |
                Q(first_name__icontains=query) |
                Q(last_name__icontains=query)
            )
            
            # Преобразуем пользователей в профили
            for user in user_list:
                try:
                    profile = user.profile
                    # Добавляем счетчик подписчиков (если есть модель Subscription)
                    try:
                        from .models import Subscription
                        profile.followers_count = Subscription.objects.filter(subscribed_to=user).count()
                    except:
                        profile.followers_count = 0
                    users.append(profile)
                except Profile.DoesNotExist:
                    # Создаем временный профиль
                    profile = Profile.objects.create(user=user)
                    profile.followers_count = 0
                    users.append(profile)
        
        # Поиск сообществ
        if search_type in ['all', 'communities']:
            communities = Community.objects.filter(
                Q(name__icontains=query) |
                Q(description__icontains=query) |
                Q(short_description__icontains=query) |
                Q(tags__icontains=query)
            )
    
    context = {
        'query': query,
        'search_type': search_type,
        'users': users[:20],
        'communities': communities[:20],
        'users_count': len(users),
        'communities_count': len(communities),
        'total_results': len(users) + len(communities)
    }
    
    return render(request, 'search.html', context)









@login_required
def communities_view(request):
    """Главная страница сообществ"""
    # Популярные сообщества
    popular_communities = Community.objects.filter(privacy='public').order_by('-member_count')[:12]
    
    # Ваши сообщества
    user_communities = []
    if request.user.is_authenticated:
        user_memberships = CommunityMember.objects.filter(
            user=request.user, 
            status='active'
        ).select_related('community')
        user_communities = [m.community for m in user_memberships]
    
    # Рекомендуемые сообщества
    recommended = Community.objects.filter(
        privacy='public'
    ).exclude(
        id__in=[c.id for c in user_communities]
    ).order_by('?')[:6]
    
    context = {
        'popular_communities': popular_communities,
        'user_communities': user_communities,
        'recommended_communities': recommended,
    }
    return render(request, 'communities/communities.html', context)

def community_search(request):
    """Поиск сообществ"""
    query = request.GET.get('q', '').strip()
    communities = Community.objects.filter(privacy='public')
    
    if query:
        # Поиск по названию, описанию и тегам
        communities = communities.filter(
            models.Q(name__icontains=query) |
            models.Q(description__icontains=query) |
            models.Q(short_description__icontains=query) |
            models.Q(tags__icontains=query)
        )
    
    # Сортировка по релевантности
    if query:
        communities = communities.annotate(
            relevance=models.Case(
                models.When(name__icontains=query, then=3),
                models.When(short_description__icontains=query, then=2),
                models.When(description__icontains=query, then=1),
                default=0,
                output_field=models.IntegerField(),
            )
        ).order_by('-relevance', '-member_count')
    else:
        communities = communities.order_by('-member_count')
    
    context = {
        'query': query,
        'communities': communities[:20],
        'results_count': communities.count(),
    }
    return render(request, 'communities/search.html', context)

@login_required
def community_create(request):
    """Создание сообщества"""
    if request.method == 'POST':
        form = CommunityCreateForm(request.POST, request.FILES)
        if form.is_valid():
            community = form.save(commit=False)
            community.creator = request.user
            
            # Сохраняем загруженные файлы
            if 'avatar_upload' in request.FILES:
                community.avatar = request.FILES['avatar_upload']
            if 'banner_upload' in request.FILES:
                community.banner = request.FILES['banner_upload']
            
            community.save()
            
            # Создатель становится админом
            CommunityMember.objects.create(
                user=request.user,
                community=community,
                role='creator',
                status='active'
            )
            
            messages.success(request, f'Сообщество "{community.name}" создано!')
            return redirect('community_detail', slug=community.slug)
    else:
        form = CommunityCreateForm()
    
    context = {
        'form': form,
        'default_colors': [
            {'name': 'Синий', 'value': '#4A76A8'},
            {'name': 'Фиолетовый', 'value': '#8A2BE2'},
            {'name': 'Зеленый', 'value': '#2E8B57'},
            {'name': 'Оранжевый', 'value': '#FF8C00'},
        ]
    }
    return render(request, 'communities/create.html', context)

def community_detail(request, slug):
    """Страница сообщества"""
    community = get_object_or_404(Community, slug=slug)
    
    # Проверяем доступ для приватных сообществ
    if community.privacy == 'private':
        if not request.user.is_authenticated:
            messages.error(request, 'Это приватное сообщество')
            return redirect('login')
        
        is_member = CommunityMember.objects.filter(
            user=request.user,
            community=community,
            status='active'
        ).exists()
        
        if not is_member and request.user != community.creator:
            messages.error(request, 'У вас нет доступа к этому сообществу')
            return redirect('communities')
    
    # Статус пользователя в сообществе
    user_status = None
    if request.user.is_authenticated:
        try:
            membership = CommunityMember.objects.get(
                user=request.user,
                community=community
            )
            user_status = {
                'role': membership.role,
                'status': membership.status,
                'notifications': membership.notifications,
                'is_member': membership.status == 'active',
                'is_pending': membership.status == 'pending',
                'is_moderator': membership.role in ['moderator', 'admin', 'creator'],
                'is_creator': request.user == community.creator,
            }
        except CommunityMember.DoesNotExist:
            user_status = {'is_member': False}
    
    # Получаем посты
    tab = request.GET.get('tab', 'latest')
    if tab == 'popular':
        # Самые популярные посты (по лайкам и комментариям)
        posts = CommunityPost.objects.filter(
            community=community
        ).annotate(
            popularity=models.F('likes__count') + models.F('comments_count') * 2
        ).order_by('-popularity', '-created_at')
    else:
        # Последние посты
        posts = CommunityPost.objects.filter(
            community=community
        ).order_by('-created_at')
    
    context = {
        'community': community,
        'posts': posts[:50],
        'user_status': user_status,
        'active_tab': tab,
        'members': CommunityMember.objects.filter(
            community=community, 
            status='active'
        ).select_related('user')[:12],
    }
    return render(request, 'communities/detail.html', context)

@login_required
@require_POST
def community_join(request, slug):
    """Вступление в сообщество"""
    community = get_object_or_404(Community, slug=slug)
    
    # Проверяем, не состоит ли уже пользователь
    existing = CommunityMember.objects.filter(
        user=request.user,
        community=community
    ).first()
    
    if existing:
        if existing.status == 'banned':
            messages.error(request, 'Вы заблокированы в этом сообществе')
        elif existing.status == 'pending':
            messages.info(request, 'Ваш запрос уже на рассмотрении')
        else:
            messages.info(request, 'Вы уже состоите в этом сообществе')
        return redirect('community_detail', slug=slug)
    
    # Определяем статус в зависимости от настроек сообщества
    if community.membership == 'open':
        status = 'active'
        role = 'member'
        message = f'Вы вступили в сообщество "{community.name}"'
    else:
        status = 'pending'
        role = 'member'
        message = 'Запрос на вступление отправлен'
    
    # Создаем запись
    CommunityMember.objects.create(
        user=request.user,
        community=community,
        role=role,
        status=status,
        notifications=True
    )
    
    # Обновляем счетчик участников
    if status == 'active':
        community.member_count += 1
        community.save()
    
    messages.success(request, message)
    return redirect('community_detail', slug=slug)

@login_required
@require_POST
def community_leave(request, slug):
    """Выход из сообщества"""
    community = get_object_or_404(Community, slug=slug)
    
    # Нельзя выйти если ты создатель
    if request.user == community.creator:
        messages.error(request, 'Создатель не может покинуть сообщество')
        return redirect('community_detail', slug=slug)
    
    # Удаляем участника
    deleted, _ = CommunityMember.objects.filter(
        user=request.user,
        community=community
    ).delete()
    
    if deleted:
        # Обновляем счетчик
        community.member_count = max(0, community.member_count - 1)
        community.save()
        messages.success(request, f'Вы вышли из сообщества "{community.name}"')
    
    return redirect('communities')

@login_required
@require_POST
def community_toggle_notifications(request, slug):
    """Включение/выключение уведомлений"""
    community = get_object_or_404(Community, slug=slug)
    
    try:
        membership = CommunityMember.objects.get(
            user=request.user,
            community=community
        )
        membership.notifications = not membership.notifications
        membership.save()
        
        status = 'включены' if membership.notifications else 'выключены'
        messages.success(request, f'Уведомления {status}')
    except CommunityMember.DoesNotExist:
        messages.error(request, 'Вы не состоите в этом сообществе')
    
    return redirect('community_detail', slug=slug)







# core_app/views.py
@login_required
def community_create_post(request, slug):
    """Создание поста в сообществе - ПОЛНОСТЬЮ ИСПРАВЛЕННАЯ ВЕРСИЯ"""
    print(f"=== НАЧАЛО СОЗДАНИЯ ПОСТА ===")
    community = get_object_or_404(Community, slug=slug)
    print(f"Сообщество: {community.name}")
    
    # Проверяем права
    can_post = False
    try:
        membership = CommunityMember.objects.get(
            user=request.user,
            community=community,
            status='active'
        )
        can_post = True
        print(f"Пользователь является участником, роль: {membership.role}")
    except CommunityMember.DoesNotExist:
        if request.user == community.creator:
            can_post = True
            print("Пользователь - создатель сообщества")
        else:
            messages.error(request, 'Вы не можете публиковать в этом сообществе')
            print("ОШИБКА: Нет прав на публикацию")
            return redirect('community_detail', slug=slug)
    
    if request.method == 'POST':
        print("\n=== ПОЛУЧЕН POST ЗАПРОС ===")
        print("Метод:", request.method)
        print("POST данные:", dict(request.POST))
        print("FILES данные:", dict(request.FILES))
        print("Пользователь:", request.user.username)
        
        # 1. Определяем тип поста из скрытого поля
        post_type = request.POST.get('post_type', 'text')
        print(f"Тип поста из формы: {post_type}")
        
        # 2. Получаем контент в зависимости от типа
        content = ''
        if post_type == 'text':
            content = request.POST.get('content_text', '').strip()
        elif post_type == 'image':
            content = request.POST.get('content_image', '').strip()
        elif post_type == 'quote':
            content = request.POST.get('content_quote', '').strip()
        elif post_type == 'link':
            content = request.POST.get('content_link', '').strip()
        
        print(f"Полученный контент: '{content}'")
        
        # 3. Получаем дополнительные поля
        image = request.FILES.get('image')
        link = request.POST.get('link', '').strip()
        author = request.POST.get('author', '').strip()
        is_nsfw = request.POST.get('is_nsfw') == 'on'
        
        print(f"Дополнительные данные:")
        print(f"- image: {image}")
        print(f"- link: {link}")
        print(f"- author: {author}")
        print(f"- is_nsfw: {is_nsfw}")
        
        # 4. Проверяем валидность данных
        errors = []
        
        # Для текстового поста нужен контент
        if post_type == 'text' and not content:
            errors.append("Текстовый пост не может быть пустым")
        
        # Для цитаты нужен контент
        if post_type == 'quote' and not content:
            errors.append("Цитата не может быть пустой")
        
        # Для изображения нужен файл или контент
        if post_type == 'image' and not image and not content:
            errors.append("Добавьте изображение или описание")
        
        # Для ссылки нужна ссылка или контент
        if post_type == 'link' and not link and not content:
            errors.append("Добавьте ссылку или описание")
        
        # Проверка изображения
        if image:
            if image.size > 10 * 1024 * 1024:  # 10MB
                errors.append("Изображение слишком большое (максимум 10MB)")
            allowed_types = ['image/jpeg', 'image/png', 'image/gif', 'image/webp']
            if image.content_type not in allowed_types:
                errors.append("Поддерживаются только JPEG, PNG, GIF и WebP")
        
        # Проверка ссылки
        if link and post_type == 'link':
            if not link.startswith(('http://', 'https://')):
                errors.append("Ссылка должна начинаться с http:// или https://")
        
        # Если есть ошибки - показываем их
        if errors:
            for error in errors:
                messages.error(request, error)
                print(f"ОШИБКА: {error}")
            return render(request, 'communities/create_post.html', {
                'community': community,
                'form_data': request.POST
            })
        
        # 5. Создаем пост
        try:
            print("\n=== СОЗДАНИЕ ПОСТА В БАЗЕ ДАННЫХ ===")
            
            # Автоматически определяем тип, если он не установлен
            if not post_type:
                if image:
                    post_type = 'image'
                elif link:
                    post_type = 'link'
                elif author:
                    post_type = 'quote'
                else:
                    post_type = 'text'
            
            # Если контент пустой, но есть изображение - ставим пробел
            final_content = content if content else ' '
            
            post = CommunityPost.objects.create(
                user=request.user,
                community=community,
                content=final_content,
                post_type=post_type,
                image=image,
                link=link if link else None,
                author=author if author else '',
                nsfw=is_nsfw
            )
            
            print(f"✓ Пост успешно создан!")
            print(f"  ID: {post.id}")
            print(f"  Тип: {post.post_type}")
            print(f"  Контент длина: {len(post.content)}")
            print(f"  Изображение: {'есть' if post.image else 'нет'}")
            print(f"  Ссылка: {post.link}")
            print(f"  Автор: {post.author}")
            
            # 6. Обновляем счетчик сообщества
            community.post_count = CommunityPost.objects.filter(community=community).count()
            community.save()
            print(f"✓ Счетчик обновлен: {community.post_count} постов")
            
            messages.success(request, 'Пост успешно опубликован!')
            return redirect('community_detail', slug=slug)
            
        except Exception as e:
            print(f"✗ ОШИБКА ПРИ СОХРАНЕНИИ: {str(e)}")
            import traceback
            traceback.print_exc()
            messages.error(request, f'Ошибка при сохранении: {str(e)}')
            return render(request, 'communities/create_post.html', {
                'community': community,
                'form_data': request.POST
            })
    
    # GET запрос - показываем форму
    print("Рендерим форму создания поста (GET запрос)")
    return render(request, 'communities/create_post.html', {
        'community': community
    })










@login_required
def community_manage(request, slug):
    """Управление сообществом (для создателя/админов)"""
    community = get_object_or_404(Community, slug=slug)
    
    # Проверяем права
    try:
        membership = CommunityMember.objects.get(
            user=request.user,
            community=community
        )
        if membership.role not in ['admin', 'creator']:
            raise CommunityMember.DoesNotExist
    except CommunityMember.DoesNotExist:
        if request.user != community.creator:
            messages.error(request, 'У вас нет прав для управления сообществом')
            return redirect('community_detail', slug=slug)
    
    # Обработка запросов на вступление
    pending_requests = CommunityMember.objects.filter(
        community=community,
        status='pending'
    ).select_related('user')
    
    # Все участники
    members = CommunityMember.objects.filter(
        community=community,
        status='active'
    ).select_related('user').order_by('-role', 'joined_at')
    
    if request.method == 'POST':
        action = request.POST.get('action')
        
        if action == 'approve_request':
            user_id = request.POST.get('user_id')
            try:
                request_member = CommunityMember.objects.get(
                    id=user_id,
                    community=community,
                    status='pending'
                )
                request_member.status = 'active'
                request_member.save()
                
                # Обновляем счетчик
                community.member_count += 1
                community.save()
                
                messages.success(request, 'Запрос одобрен')
            except CommunityMember.DoesNotExist:
                messages.error(request, 'Запрос не найден')
        
        elif action == 'reject_request':
            user_id = request.POST.get('user_id')
            CommunityMember.objects.filter(
                id=user_id,
                community=community,
                status='pending'
            ).delete()
            messages.success(request, 'Запрос отклонен')
        
        elif action == 'change_role':
            user_id = request.POST.get('user_id')
            new_role = request.POST.get('role')
            try:
                member = CommunityMember.objects.get(
                    id=user_id,
                    community=community
                )
                # Нельзя изменить роль создателя
                if member.role != 'creator':
                    member.role = new_role
                    member.save()
                    messages.success(request, 'Роль изменена')
            except CommunityMember.DoesNotExist:
                messages.error(request, 'Участник не найден')
        
        elif action == 'remove_member':
            user_id = request.POST.get('user_id')
            try:
                member = CommunityMember.objects.get(
                    id=user_id,
                    community=community
                )
                # Нельзя удалить создателя
                if member.role != 'creator':
                    member.delete()
                    
                    # Обновляем счетчик
                    community.member_count = max(0, community.member_count - 1)
                    community.save()
                    
                    messages.success(request, 'Участник удален')
            except CommunityMember.DoesNotExist:
                messages.error(request, 'Участник не найден')
        
        return redirect('community_manage', slug=slug)
    
    context = {
        'community': community,
        'pending_requests': pending_requests,
        'members': members,
    }
    return render(request, 'communities/manage.html', context)





# views.py - добавьте функцию

def search(request):
    form = SearchForm(request.GET or None)
    users = []
    communities = []
    posts = []
    query = ''
    search_type = 'all'
    
    if form.is_valid():
        query = form.cleaned_data['query']
        search_type = form.cleaned_data['search_type']
        
        if query:
            if search_type in ['all', 'users']:
                # Поиск пользователей
                users = Profile.objects.search(query)[:10]
            
            if search_type in ['all', 'communities']:
                # Поиск сообществ
                communities = Community.objects.search(query)[:10]
            
            if search_type in ['all', 'posts']:
                # Поиск постов
                posts = CommunityPost.objects.filter(
                    Q(content__icontains=query) |
                    Q(author__icontains=query)
                ).select_related('user', 'community')[:10]
    
    context = {
        'form': form,
        'query': query,
        'search_type': search_type,
        'users': users,
        'communities': communities,
        'posts': posts,
        'users_count': len(users),
        'communities_count': len(communities),
        'posts_count': len(posts),
        'total_results': len(users) + len(communities) + len(posts)
    }
    
    return render(request, 'search.html', context)

def quick_search(request):
    """Быстрый поиск для автозаполнения (AJAX)"""
    query = request.GET.get('q', '')
    results = []
    
    if query and len(query) >= 2:
        # Пользователи
        users = User.objects.filter(
            Q(username__icontains=query) |
            Q(first_name__icontains=query) |
            Q(last_name__icontains=query)
        )[:5]
        
        for user in users:
            results.append({
                'type': 'user',
                'id': user.id,
                'username': user.username,
                'name': user.get_full_name() or user.username,
                'avatar': user.profile.avatar.url if hasattr(user, 'profile') and user.profile.avatar else None,
                'url': reverse('profile', args=[user.username])
            })
        
        # Сообщества
        communities = Community.objects.filter(
            Q(name__icontains=query) |
            Q(description__icontains=query)
        )[:5]
        
        for community in communities:
            results.append({
                'type': 'community',
                'id': community.id,
                'name': community.name,
                'description': community.short_description or community.description[:100],
                'avatar': community.avatar.url if community.avatar else None,
                'member_count': community.member_count,
                'url': reverse('community_detail', args=[community.slug])
            })
    
    return JsonResponse({'results': results})











# Добавляем в views.py

@login_required
def subscriptions_view(request):
    """Главная страница подписок с лентой"""
    # Получаем ленту постов
    feed_posts = User.objects.get_feed_for_user(request.user)
    
    # Пагинация
    paginator = Paginator(feed_posts, 20)
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)
    
    # Получаем статистику
    stats = User.objects.get_subscription_stats(request.user)
    
    # Получаем список подписок пользователя
    subscriptions = Subscription.objects.filter(
        subscriber=request.user
    ).select_related('subscribed_to', 'subscribed_to__profile').order_by('-created_at')
    
    # Получаем рекомендации для подписки
    recommendations = User.objects.exclude(
        Q(id=request.user.id) | 
        Q(id__in=subscriptions.values('subscribed_to'))
    ).annotate(
        followers_count=Count('subscribers'),
        post_count=Count('post')
    ).order_by('-followers_count', '-post_count')[:5]
    
    context = {
        'page_obj': page_obj,
        'feed_posts': page_obj.object_list,
        'subscriptions': subscriptions,
        'recommendations': recommendations,
        'stats': stats,
        'active_tab': 'feed'  # Для навигации
    }
    
    return render(request, 'subscriptions.html', context)

@login_required
def subscriptions_list_view(request):
    """Страница со списком подписок"""
    subscriptions = Subscription.objects.filter(
        subscriber=request.user
    ).select_related('subscribed_to', 'subscribed_to__profile').order_by('-created_at')
    
    # Пагинация
    paginator = Paginator(subscriptions, 30)
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)
    
    stats = User.objects.get_subscription_stats(request.user)
    
    context = {
        'page_obj': page_obj,
        'subscriptions': page_obj.object_list,
        'stats': stats,
        'active_tab': 'subscriptions'
    }
    
    return render(request, 'subscriptions_list.html', context)

@login_required
def subscribers_list_view(request):
    """Страница со списком подписчиков"""
    subscribers = Subscription.objects.filter(
        subscribed_to=request.user
    ).select_related('subscriber', 'subscriber__profile').order_by('-created_at')
    
    # Проверяем взаимные подписки
    for sub in subscribers:
        sub.is_mutual = Subscription.objects.filter(
            subscriber=request.user,
            subscribed_to=sub.subscriber
        ).exists()
    
    paginator = Paginator(subscribers, 30)
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)
    
    stats = User.objects.get_subscription_stats(request.user)
    
    context = {
        'page_obj': page_obj,
        'subscribers': page_obj.object_list,
        'stats': stats,
        'active_tab': 'subscribers'
    }
    
    return render(request, 'subscribers_list.html', context)

@login_required
def toggle_subscription(request, user_id):
    """Переключить подписку на пользователя (AJAX)"""
    if request.method == 'POST' and request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        try:
            target_user = User.objects.get(id=user_id)
            
            # Нельзя подписаться на себя
            if target_user == request.user:
                return JsonResponse({'error': 'Нельзя подписаться на себя'}, status=400)
            
            # Проверяем существующую подписку
            subscription, created = Subscription.objects.get_or_create(
                subscriber=request.user,
                subscribed_to=target_user
            )
            
            if not created:
                # Если подписка уже есть - удаляем
                subscription.delete()
                is_subscribed = False
            else:
                is_subscribed = True
            
            # Обновляем статистику
            stats = User.objects.get_subscription_stats(request.user)
            
            return JsonResponse({
                'success': True,
                'is_subscribed': is_subscribed,
                'stats': stats,
                'message': 'Вы подписались' if is_subscribed else 'Вы отписались'
            })
            
        except User.DoesNotExist:
            return JsonResponse({'error': 'Пользователь не найден'}, status=404)
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)
    
    return JsonResponse({'error': 'Некорректный запрос'}, status=400)

@login_required
def toggle_notifications(request, subscription_id):
    """Включить/выключить уведомления для подписки (AJAX)"""
    if request.method == 'POST' and request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        try:
            subscription = Subscription.objects.get(
                id=subscription_id,
                subscriber=request.user
            )
            
            subscription.notifications = not subscription.notifications
            subscription.save()
            
            return JsonResponse({
                'success': True,
                'notifications': subscription.notifications,
                'message': 'Уведомления включены' if subscription.notifications else 'Уведомления выключены'
            })
            
        except Subscription.DoesNotExist:
            return JsonResponse({'error': 'Подписка не найдена'}, status=404)
    
    return JsonResponse({'error': 'Некорректный запрос'}, status=400)

@login_required
def load_more_feed(request):
    """Загрузка дополнительных постов в ленту (AJAX)"""
    if request.method == 'GET' and request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        page = request.GET.get('page', 1)
        
        feed_posts = User.objects.get_feed_for_user(request.user)
        paginator = Paginator(feed_posts, 10)
        
        try:
            page_obj = paginator.page(page)
            
            posts_data = []
            for post in page_obj.object_list:
                posts_data.append({
                    'id': post.id,
                    'content': post.content,
                    'created_at': post.created_at.strftime('%d.%m.%Y %H:%M'),
                    'user': {
                        'username': post.user.username,
                        'avatar_url': post.user.profile.avatar.url if post.user.profile.avatar else '',
                        'display_name': post.user.get_full_name() or post.user.username
                    },
                    'likes_count': post.likes.count(),
                    'comments_count': post.comments.count(),
                    'user_liked': hasattr(post, 'user_liked') and post.user_liked
                })
            
            return JsonResponse({
                'success': True,
                'posts': posts_data,
                'has_next': page_obj.has_next(),
                'next_page': page_obj.next_page_number() if page_obj.has_next() else None
            })
            
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)
    
    return JsonResponse({'error': 'Некорректный запрос'}, status=400)








# core_app/views.py - ИСПРАВЛЕННАЯ ВЕРСИЯ


@login_required
def notifications_view(request):
    """Страница уведомлений с реальными данными"""
    # Получаем все уведомления пользователя
    notifications = Notification.objects.filter(recipient=request.user)
    
    # Если нужно, помечаем все как прочитанные при заходе на страницу
    if request.GET.get('mark_all_read'):
        notifications.filter(read=False).update(read=True)
        return redirect('notifications')
    
    # Пагинация
    paginator = Paginator(notifications, 20)
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)
    
    # Получаем статистику
    unread_count = notifications.filter(read=False).count()
    total_count = notifications.count()
    
    context = {
        'notifications': page_obj,
        'page_obj': page_obj,
        'unread_count': unread_count,
        'total_count': total_count,
    }
    
    return render(request, 'notifications.html', context)

@login_required
@require_POST
@csrf_exempt
def mark_notification_read(request, notification_id):
    """Пометить одно уведомление как прочитанное (AJAX)"""
    notification = get_object_or_404(
        Notification, 
        id=notification_id, 
        recipient=request.user
    )
    
    notification.read = True
    notification.save()
    
    return JsonResponse({
        'success': True,
        'notification_id': notification_id
    })

@login_required
@require_POST
def mark_all_notifications_read(request):
    """Пометить все уведомления как прочитанные"""
    Notification.objects.filter(
        recipient=request.user,
        read=False
    ).update(read=True)
    
    return JsonResponse({'success': True})

@login_required
@require_POST
def delete_notification(request, notification_id):
    """Удалить уведомление"""
    notification = get_object_or_404(
        Notification, 
        id=notification_id, 
        recipient=request.user
    )
    
    notification.delete()
    
    return JsonResponse({
        'success': True,
        'notification_id': notification_id
    })






# core_app/views.py
def unread_notifications_count(request):
    """Возвращает количество непрочитанных уведомлений (для шапки сайта)"""
    if request.user.is_authenticated:
        count = Notification.objects.filter(
            recipient=request.user,
            read=False
        ).count()
    else:
        count = 0
    
    return JsonResponse({'count': count})






# core_app/views.py - добавьте эти функции

def tags_view(request):
    """Страница с популярными тегами"""
    # Получаем теги из постов (если у вас есть поле tags в модели Post)
    posts_with_tags = Post.objects.exclude(tags__isnull=True).exclude(tags__exact='')
    
    # Извлекаем теги и считаем их количество
    tag_counts = {}
    for post in posts_with_tags:
        if post.tags:
            # Предполагаем, что теги разделены запятыми
            tags = [tag.strip().lower() for tag in post.tags.split(',') if tag.strip()]
            for tag in tags:
                tag_counts[tag] = tag_counts.get(tag, 0) + 1
    
    # Сортируем по популярности
    popular_tags = sorted(tag_counts.items(), key=lambda x: x[1], reverse=True)[:50]
    
    context = {
        'popular_tags': popular_tags,
    }
    return render(request, 'core_app/tags.html', context)

def tag_detail(request, tag_name):
    """Страница постов с определенным тегом"""
    # Поиск постов, содержащих этот тег
    posts = Post.objects.filter(
        tags__icontains=tag_name
    ).order_by('-created_at')
    
    context = {
        'tag_name': tag_name,
        'posts': posts,
        'posts_count': posts.count(),
    }
    return render(request, 'core_app/tag_detail.html', context)