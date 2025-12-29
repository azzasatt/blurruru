from django.urls import path
from . import views
# В core_app/urls.py добавляем:

from .views import (subscriptions_view, subscriptions_list_view, 
                   subscribers_list_view, toggle_subscription,
                   toggle_notifications, load_more_feed)

urlpatterns = [
    # ... другие URL ...
    
    # Подписки
    path('subscriptions/', subscriptions_view, name='subscriptions'),
    path('subscriptions/list/', subscriptions_list_view, name='subscriptions_list'),
    path('subscribers/list/', subscribers_list_view, name='subscribers_list'),
    path('api/toggle-subscription/<int:user_id>/', toggle_subscription, name='toggle_subscription'),
    path('api/toggle-notifications/<int:subscription_id>/', toggle_notifications, name='toggle_notifications'),
    path('api/load-more-feed/', load_more_feed, name='load_more_feed'),
]


urlpatterns = [
    # ==================== ГЛАВНЫЕ СТРАНИЦЫ ====================
    path('', views.home, name='home'),
    path('explore/', views.explore, name='explore'),
    path('search/', views.search, name='search'),
    path('quick-search/', views.quick_search, name='quick_search'),
    
    # ==================== АУТЕНТИФИКАЦИЯ ====================
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('settings/', views.settings_view, name='settings'),
    path('notifications/', views.notifications_view, name='notifications'),
    
    # ==================== ПОЛЬЗОВАТЕЛИ ====================
    # СНАЧАЛА специфичные пути (с edit), ПОТОМ общие
    path('profile/<str:username>/edit/', views.edit_profile, name='edit_profile'),
    path('profile/<str:username>/', views.profile_view, name='profile'),
    path('settings/', views.settings_view, name='settings'),
    path('subscriptions/', views.subscriptions_view, name='subscriptions'),
    
    # ==================== ПОСТЫ ====================
    path('create-post/', views.create_post, name='create_post'),
    path('post/<int:pk>/', views.post_detail, name='post_detail'),
    path('post/<int:pk>/edit/', views.edit_post, name='edit_post'),
    path('post/<int:pk>/delete/', views.delete_post, name='delete_post'),
    path('post/<int:pk>/like/', views.like_post, name='like_post'),
    path('post/<int:pk>/comment/', views.add_comment, name='add_comment'),

    path('tags/', views.tags_view, name='tags'),
    path('tag/<str:tag_name>/', views.tag_detail, name='tag_detail'),
    
    # ==================== КОММЕНТАРИИ ====================
    path('comment/<int:pk>/delete/', views.delete_comment, name='delete_comment'),
    
    # ==================== СОЦИАЛЬНЫЕ ====================
    path('messages/', views.messages_view, name='messages'),
    path('messages/<int:user_id>/', views.conversation_view, name='conversation'),
    
    # Сообщества
    path('communities/', views.communities_view, name='communities'),
    path('communities/search/', views.community_search, name='community_search'),
    path('communities/create/', views.community_create, name='community_create'),
    path('communities/<slug:slug>/', views.community_detail, name='community_detail'),
    path('communities/<slug:slug>/join/', views.community_join, name='community_join'),
    path('communities/<slug:slug>/leave/', views.community_leave, name='community_leave'),
    path('communities/<slug:slug>/notifications/', views.community_toggle_notifications, name='community_toggle_notifications'),
    path('communities/<slug:slug>/post/', views.community_create_post, name='community_create_post'),
    path('communities/<slug:slug>/manage/', views.community_manage, name='community_manage'),



 # API для работы с уведомлениями
    path('api/notifications/mark-read/<int:notification_id>/', 
         views.mark_notification_read, 
         name='mark_notification_read'),
    
    path('api/notifications/mark-all-read/', 
         views.mark_all_notifications_read, 
         name='mark_all_notifications_read'),
    
    path('api/notifications/delete/<int:notification_id>/', 
         views.delete_notification, 
         name='delete_notification'),
    
    path('api/notifications/unread-count/', 
         views.unread_notifications_count, 
         name='unread_notifications_count'),


 
    # Подписки
    path('subscriptions/', subscriptions_view, name='subscriptions'),
    path('subscriptions/list/', subscriptions_list_view, name='subscriptions_list'),
    path('subscribers/list/', subscribers_list_view, name='subscribers_list'),
    path('api/toggle-subscription/<int:user_id>/', toggle_subscription, name='toggle_subscription'),
    path('api/toggle-notifications/<int:subscription_id>/', toggle_notifications, name='toggle_notifications'),
    path('api/load-more-feed/', load_more_feed, name='load_more_feed'),
]