from django.apps import AppConfig


class ApimovilesConfig(AppConfig):
    name = 'apimoviles'

    def ready(self):
        from . import signals

        return signals
