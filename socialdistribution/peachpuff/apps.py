from django.apps import AppConfig
from django.contrib.auth import get_user_model
from django.conf import settings


class PeachpuffConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'peachpuff'

    def ready(self):
        print(f"[INIT] setting up {self.name}")
        User = get_user_model()
        data = getattr(settings, "REMOTE_USER", None)
        if not data:
            print("[INIT] REMOTE_USER not in settings")
            return
        try:
            if not User.objects.filter(username=data['username']).exists():
                User.objects.create_user(username=data['username'], password=data['password'])
                print(f"[INIT] created Remote node User with username {data['username']}")

            else:
                print("[INIT] Remote node User already exists with username: {data['username']}")
        except:
            print("could not access User database")
