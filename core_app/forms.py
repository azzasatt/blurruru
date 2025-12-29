from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import Profile, Post, Comment
from django.contrib.auth.forms import PasswordChangeForm
from .models import Community, CommunityMember, CommunityPost
from django.core.validators import RegexValidator, URLValidator
import re


# 1. ФОРМА РЕГИСТРАЦИИ (с виджетами для красивого отображения)
class CustomUserCreationForm(UserCreationForm):
    email = forms.EmailField(
        required=True,
        help_text="Обязательное поле. На этот email можно восстановить пароль.",
        widget=forms.EmailInput(attrs={
            'class': 'form-input',
            'placeholder': 'ваш.email@example.com',
            'id': 'id_email'
        })
    )

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if email:
            email = email.strip().lower()
            if User.objects.filter(email=email).exists():
                raise forms.ValidationError('Этот email уже используется.')
        return email
    
    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        if commit:
            user.save()
        return user
    
    username = forms.CharField(
        max_length=150,
        help_text="Только буквы, цифры и @/./+/-/_",
        widget=forms.TextInput(attrs={
            'class': 'form-input',
            'placeholder': 'например, creative_soul',
            'id': 'id_username'
        })
    )
    
    password1 = forms.CharField(
        label="Пароль",
        strip=False,
        widget=forms.PasswordInput(attrs={
            'class': 'form-input',
            'placeholder': 'Придумайте надежный пароль',
            'id': 'id_password1',
            'autocomplete': 'new-password'
        }),
        help_text="Минимум 8 символов. Рекомендуем использовать буквы, цифры и символы."
    )
    
    password2 = forms.CharField(
        label="Подтверждение пароля",
        strip=False,
        widget=forms.PasswordInput(attrs={
            'class': 'form-input',
            'placeholder': 'Повторите пароль',
            'id': 'id_password2',
            'autocomplete': 'new-password'
        })
    )
    
    class Meta:
        model = User
        fields = ['username', 'email', 'password1', 'password2']
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Убираем стандартные help_text от Django
        self.fields['username'].help_text = "Только буквы, цифры и @/./+/-/_"
    
    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        if commit:
            user.save()
            # Создаем профиль для нового пользователя
            Profile.objects.create(user=user)
        return user

# 2. ФОРМА ДЛЯ РЕДАКТИРОВАНИЯ ПРОФИЛЯ
class ProfileUpdateForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ['bio', 'avatar']
        widgets = {
            'bio': forms.Textarea(attrs={
                'rows': 4,
                'placeholder': 'Расскажите о себе...',
                'class': 'form-control'
            }),
            'avatar': forms.FileInput(attrs={
                'class': 'form-control'
            })
        }

# 3. ФОРМА ДЛЯ СОЗДАНИЯ/РЕДАКТИРОВАНИЯ ПОСТА
class PostForm(forms.ModelForm):
    # Добавим кастомное поле для тегов
    tags_input = forms.CharField(
        required=False,
        max_length=200,
        widget=forms.TextInput(attrs={
            'placeholder': 'python, django, programming',
            'class': 'form-control'
        }),
        help_text="Введите теги через запятую"
    )
    
    class Meta:
        model = Post
        fields = ['post_type', 'content', 'image', 'author']
        widgets = {
            'post_type': forms.Select(attrs={
                'class': 'form-control',
                'onchange': 'toggleFields()'
            }),
            'content': forms.Textarea(attrs={
                'rows': 5,
                'placeholder': 'Что у вас нового?',
                'class': 'form-control'
            }),
            'image': forms.FileInput(attrs={
                'class': 'form-control',
                'accept': 'image/*'
            }),
            'author': forms.TextInput(attrs={
                'placeholder': 'Автор цитаты (только для цитат)',
                'class': 'form-control'
            })
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Если редактируем существующий пост - показываем теги
        if self.instance and self.instance.tags:
            self.fields['tags_input'].initial = self.instance.tags
    
    def save(self, commit=True, user=None):
        post = super().save(commit=False)
        if user:
            post.user = user
        
        # Сохраняем теги
        tags = self.cleaned_data.get('tags_input', '')
        post.tags = tags.strip()
        
        if commit:
            post.save()
        return post

# 4. УПРОЩЕННАЯ ФОРМА ДЛЯ БЫСТРОГО ТЕКСТОВОГО ПОСТА
class QuickPostForm(forms.ModelForm):
    class Meta:
        model = Post
        fields = ['content']
        widgets = {
            'content': forms.Textarea(attrs={
                'rows': 3,
                'placeholder': 'Что происходит?',
                'class': 'form-control',
                'style': 'resize: none;'
            })
        }

# 5. ФОРМА ДЛЯ КОММЕНТАРИЕВ
class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ['content']
        widgets = {
            'content': forms.Textarea(attrs={
                'rows': 2,
                'placeholder': 'Напишите комментарий...',
                'class': 'form-control',
                'style': 'resize: none;'
            })
        }

# 6. ФОРМА ДЛЯ ПОИСКА
class SearchForm(forms.Form):
    query = forms.CharField(
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={
            'placeholder': 'Поиск постов или тегов...',
            'class': 'form-control'
        })
    )
    
    search_in = forms.ChoiceField(
        choices=[
            ('posts', 'Посты'),
            ('users', 'Пользователи'),
            ('tags', 'Теги')
        ],
        initial='posts',
        widget=forms.RadioSelect(attrs={
            'class': 'form-check-input'
        })
    )

# 7. ФОРМА ДЛЯ ФИЛЬТРАЦИИ ПО ТИПУ ПОСТА
class PostFilterForm(forms.Form):
    POST_TYPE_CHOICES = [
        ('all', 'Все типы'),
        ('text', '📝 Текст'),
        ('photo', '📸 Фото'),
        ('quote', '💬 Цитаты')
    ]
    
    post_type = forms.ChoiceField(
        choices=POST_TYPE_CHOICES,
        initial='all',
        required=False,
        widget=forms.Select(attrs={
            'class': 'form-control',
            'onchange': 'this.form.submit()'
        })
    )

# 8. ФОРМА ДЛЯ ЛИЧНЫХ СООБЩЕНИЙ
class MessageForm(forms.Form):
    recipient = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={
            'placeholder': 'Имя пользователя',
            'class': 'form-control'
        })
    )
    content = forms.CharField(
        widget=forms.Textarea(attrs={
            'rows': 3,
            'placeholder': 'Текст сообщения...',
            'class': 'form-control'
        })
    )

# 9. ФОРМА ДЛЯ СМЕНЫ ПАРОЛЯ (можно использовать встроенную Django)
from django.contrib.auth.forms import PasswordChangeForm

# 10. ФОРМА ДЛЯ РЕДАКТИРОВАНИЯ EMAIL
class EmailUpdateForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['email']
        widgets = {
            'email': forms.EmailInput(attrs={
                'class': 'form-control',
                'placeholder': 'Новый email'
            })
        }





class ProfileUpdateForm(forms.ModelForm):
    username = forms.CharField(max_length=150, required=True)
    first_name = forms.CharField(max_length=30, required=False)
    last_name = forms.CharField(max_length=30, required=False)
    email = forms.EmailField(required=True)

    class Meta:
        model = Profile
        fields = ['avatar', 'is_private', 'email_notifications']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['avatar'].widget.attrs.update({'class': 'form-control'})
        self.fields['is_private'].widget.attrs.update({'class': 'form-check-input'})
        self.fields['email_notifications'].widget.attrs.update({'class': 'form-check-input'})

class CustomPasswordChangeForm(PasswordChangeForm):
    old_password = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'form-control'}))
    new_password1 = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'form-control'}))
    new_password2 = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'form-control'}))






class ProfileForm(forms.ModelForm):
    username = forms.CharField(max_length=150, required=True)
    email = forms.EmailField(required=True)
    first_name = forms.CharField(max_length=30, required=False)
    last_name = forms.CharField(max_length=30, required=False)
    
    class Meta:
        model = Profile
        fields = ['bio', 'location', 'website', 'birth_date', 'avatar']
        widgets = {
            'bio': forms.Textarea(attrs={'rows': 4}),
            'birth_date': forms.DateInput(attrs={'type': 'date'}),
        }
    
    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        if self.user:
            self.fields['username'].initial = self.user.username
            self.fields['email'].initial = self.user.email
            self.fields['first_name'].initial = self.user.first_name
            self.fields['last_name'].initial = self.user.last_name
    
    def save(self, commit=True):
        profile = super().save(commit=False)
        
        # Обновляем данные пользователя
        if self.user:
            self.user.username = self.cleaned_data['username']
            self.user.email = self.cleaned_data['email']
            self.user.first_name = self.cleaned_data['first_name']
            self.user.last_name = self.cleaned_data['last_name']
            if commit:
                self.user.save()
        
        if commit:
            profile.save()
        
        return profile

class SecurityForm(forms.Form):
    current_password = forms.CharField(
        widget=forms.PasswordInput,
        label="Текущий пароль"
    )
    new_password = forms.CharField(
        widget=forms.PasswordInput,
        label="Новый пароль",
        min_length=8
    )
    confirm_password = forms.CharField(
        widget=forms.PasswordInput,
        label="Подтвердите новый пароль"
    )
    
    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)
    
    def clean(self):
        cleaned_data = super().clean()
        new_password = cleaned_data.get('new_password')
        confirm_password = cleaned_data.get('confirm_password')
        current_password = cleaned_data.get('current_password')
        
        # Проверка текущего пароля
        if not self.user.check_password(current_password):
            self.add_error('current_password', 'Неверный текущий пароль')
        
        # Проверка совпадения новых паролей
        if new_password and confirm_password and new_password != confirm_password:
            self.add_error('confirm_password', 'Пароли не совпадают')
        
        return cleaned_data

class PrivacyForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ['privacy_settings']
        widgets = {
            'privacy_settings': forms.HiddenInput()
        }






# forms.py - добавляем в конец
# core_app/forms.py

class CommunityCreateForm(forms.ModelForm):
    class Meta:
        model = Community
        fields = ['name', 'slug', 'description', 'short_description', 
                  'privacy', 'membership', 'tags']
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Название сообщества',
                'maxlength': '100'
            }),
            'slug': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'ссылка-на-сообщество',
                'maxlength': '50'
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'placeholder': 'Подробное описание сообщества',
                'rows': 6
            }),
            'short_description': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Краткое описание (до 200 символов)',
                'maxlength': '200'
            }),
            'privacy': forms.Select(attrs={'class': 'form-control'}),
            'membership': forms.Select(attrs={'class': 'form-control'}),
            'tags': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'теги, через, запятую'
            }),
        }
    
    # Дополнительные поля для загрузки файлов
    avatar_upload = forms.ImageField(
        required=False,
        widget=forms.FileInput(attrs={
            'class': 'form-control',
            'accept': 'image/*'
        }),
        help_text='Аватар сообщества (рекомендуется 400x400px)'
    )
    
    banner_upload = forms.ImageField(
        required=False,
        widget=forms.FileInput(attrs={
            'class': 'form-control',
            'accept': 'image/*'
        }),
        help_text='Баннер сообщества (рекомендуется 1500x500px)'
    )
    
    primary_color = forms.CharField(
        max_length=7,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'type': 'color',
            'value': '#4A76A8'
        }),
        help_text='Основной цвет сообщества'
    )
    
    rules = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'placeholder': 'Правила сообщества (по одному на строку)',
            'rows': 4
        })
    )
    
    def clean_slug(self):
        slug = self.cleaned_data.get('slug')
        if slug:
            # Проверяем формат slug
            if not re.match(r'^[a-z0-9-]+$', slug):
                raise forms.ValidationError(
                    'Slug может содержать только латинские буквы в нижнем регистре, цифры и дефисы'
                )
            
            # Проверяем уникальность
            if Community.objects.filter(slug=slug).exists():
                raise forms.ValidationError('Сообщество с таким адресом уже существует')
        
        return slug
    
    def clean_tags(self):
        tags = self.cleaned_data.get('tags', '')
        if tags:
            # Преобразуем теги в нижний регистр и удаляем лишние пробелы
            tags_list = [tag.strip().lower() for tag in tags.split(',') if tag.strip()]
            return ', '.join(tags_list)
        return tags

class CommunityPostForm(forms.ModelForm):
    class Meta:
        model = CommunityPost
        fields = ['content', 'image', 'link', 'author', 'post_type']
        widgets = {
            'content': forms.Textarea(attrs={
                'class': 'form-control',
                'placeholder': 'Что хотите обсудить?',
                'rows': 4
            }),
            'image': forms.FileInput(attrs={'class': 'form-control'}),
            'link': forms.URLInput(attrs={
                'class': 'form-control',
                'placeholder': 'https://example.com'
            }),
            'author': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Автор цитаты (необязательно)'
            }),
            'post_type': forms.HiddenInput(),
        }

class CommunitySettingsForm(forms.ModelForm):
    class Meta:
        model = Community
        fields = ['name', 'description', 'short_description', 'privacy', 'membership']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 6}),
            'short_description': forms.TextInput(attrs={'class': 'form-control'}),
            'privacy': forms.Select(attrs={'class': 'form-control'}),
            'membership': forms.Select(attrs={'class': 'form-control'}),
        }

class CommunityJoinRequestForm(forms.ModelForm):
    message = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'placeholder': 'Расскажите о себе и почему хотите вступить в сообщество',
            'rows': 3
        })
    )
    
    class Meta:
        model = CommunityMember
        fields = ['message']




# forms.py - добавьте в конец
class SearchForm(forms.Form):
    query = forms.CharField(
        max_length=100,
        required=True,
        widget=forms.TextInput(attrs={
            'placeholder': 'Поиск пользователей и сообществ...',
            'autocomplete': 'off',
            'autofocus': 'autofocus',
            'class': 'search-input',
            'id': 'search-input'
        }),
        label=''
    )
    search_type = forms.ChoiceField(
        choices=[
            ('all', 'Всё'),
            ('users', 'Люди'),
            ('communities', 'Сообщества'),
            ('posts', 'Посты')
        ],
        initial='all',
        widget=forms.RadioSelect(attrs={'class': 'search-type-radio'}),
        required=False
    )