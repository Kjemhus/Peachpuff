from django.apps import AppConfig
from django.contrib.auth import get_user_model
from django.conf import settings
from django.db.models.signals import post_migrate

def ensure_remote_user(sender, **kwargs):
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
            print(f"[INIT] Remote node User already exists with username: {data['username']}")
    except:
        print("could not access User database")

class PeachpuffConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'peachpuff'

    def ready(self):
        post_migrate.connect(ensure_remote_user, sender=self)

