import secrets
from datetime import timedelta
from hashlib import sha256
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from accounts.models import User
from audit.models import record
from bridge.models import ApiKey
from catalog.views import allowed


class Command(BaseCommand):
    help = "Emitir chave de leitura do catálogo por 30 dias ou revogar todas as chaves da conta."

    def add_arguments(self, parser):
        parser.add_argument("username")
        parser.add_argument("--revoke", action="store_true")

    def handle(self, *args, **options):
        user = User.objects.filter(username=options["username"]).first()
        if not user:
            raise CommandError("Conta desconhecida.")
        if options["revoke"]:
            ApiKey.objects.filter(owner=user).delete()
            record(None,"credential","Revogou chaves da API",user.pk)
            return
        if not allowed(user):
            raise CommandError("Conta sem acesso ao catálogo.")
        key = secrets.token_urlsafe(40)
        ApiKey.objects.create(owner=user, digest=sha256(key.encode()).hexdigest(),
                              expires=timezone.now()+timedelta(days=30),session_version=user.session_version)
        record(None,"credential","Emitiu chave da API",user.pk)
        self.stdout.write(key)
