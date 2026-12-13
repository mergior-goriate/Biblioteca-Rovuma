import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('catalog', '0010_scientificharvest_scientificrecord'),
        ('circulation', '0001_initial'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='lendingrule',
            name='pickup_hours',
            field=models.PositiveSmallIntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='lendingrule',
            name='reminder_days',
            field=models.PositiveSmallIntegerField(blank=True, null=True),
        ),
        migrations.CreateModel(
            name='Notice',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('event_key', models.CharField(max_length=120)),
                ('text', models.TextField()),
                ('created', models.DateTimeField(auto_now_add=True)),
                ('read_at', models.DateTimeField(blank=True, null=True)),
                ('recipient', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='circulation_notices', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ('-created', '-pk'),
                'constraints': [models.UniqueConstraint(fields=('recipient', 'event_key'), name='unique_inbox_event')],
            },
        ),
        migrations.CreateModel(
            name='Reservation',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('created', models.DateTimeField(default=django.utils.timezone.now)),
                ('ready_at', models.DateTimeField(blank=True, null=True)),
                ('expires', models.DateTimeField(blank=True, null=True)),
                ('closed', models.DateTimeField(blank=True, null=True)),
                ('state', models.CharField(choices=[('waiting', 'Em fila'), ('ready', 'Para levantamento'), ('cancelled', 'Cancelada'), ('expired', 'Expirada'), ('collected', 'Levantada')], default='waiting', max_length=12)),
                ('copy', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to='catalog.copy')),
                ('edition', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='catalog.edition')),
                ('loan', models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to='circulation.physicalloan')),
                ('location', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='catalog.location')),
                ('reader', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='reservations', to=settings.AUTH_USER_MODEL)),
                ('rule', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='circulation.lendingrule')),
            ],
            options={
                'ordering': ('created', 'pk'),
                'indexes': [models.Index(fields=['edition', 'state', 'created'], name='physical_queue')],
                'constraints': [models.UniqueConstraint(condition=models.Q(('closed__isnull', True)), fields=('reader', 'edition'), name='one_active_request_per_edition'), models.UniqueConstraint(condition=models.Q(('state', 'ready')), fields=('copy',), name='one_pickup_per_copy'), models.CheckConstraint(condition=models.Q(models.Q(('closed__isnull', True), ('copy__isnull', True), ('expires__isnull', True), ('loan__isnull', True), ('ready_at__isnull', True), ('state', 'waiting')), models.Q(('closed__isnull', True), ('copy__isnull', False), ('expires__gt', models.F('ready_at')), ('expires__isnull', False), ('loan__isnull', True), ('ready_at__isnull', False), ('state', 'ready')), models.Q(('closed__isnull', False), ('loan__isnull', True), ('state__in', ['expired', 'cancelled'])), models.Q(('closed__isnull', False), ('copy__isnull', False), ('loan__isnull', False), ('state', 'collected')), _connector='OR'), name='valid_physical_reservation')],
            },
        ),
    ]
