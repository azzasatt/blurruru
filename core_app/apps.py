from django.apps import AppConfig


class CoreAppConfig(AppConfig):
    name = 'core_app'
    
    def ready(self):
        import core_app.signals  # Импортируем сигналы