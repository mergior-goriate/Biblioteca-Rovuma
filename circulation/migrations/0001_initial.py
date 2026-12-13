import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ('auth', '0012_alter_user_first_name_max_length'),
        ('catalog', '0010_scientificharvest_scientificrecord'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='LendingRule',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('reference', models.CharField(max_length=160, unique=True)),
                ('enabled', models.BooleanField(default=False)),
                ('kind', models.CharField(max_length=20)),
                ('max_open', models.PositiveSmallIntegerField()),
                ('days', models.PositiveSmallIntegerField()),
                ('max_renewals', models.PositiveSmallIntegerField()),
                ('copies', models.ManyToManyField(blank=True, to='catalog.copy')),
                ('location', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='catalog.location')),
                ('operators', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='desk_rules', to='auth.group')),
                ('readers', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='reader_rules', to='auth.group')),
            ],
        ),
        migrations.CreateModel(
            name='PhysicalLoan',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('reference', models.CharField(max_length=160)),
                ('inventory', models.CharField(max_length=100)),
                ('title', models.CharField(max_length=300)),
                ('issued_at', models.DateTimeField(default=django.utils.timezone.now)),
                ('days', models.PositiveSmallIntegerField()),
                ('max_renewals', models.PositiveSmallIntegerField()),
                ('initial_due', models.DateField()),
                ('due', models.DateField()),
                ('returned_at', models.DateTimeField(blank=True, null=True)),
                ('copy', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='physical_loans', to='catalog.copy')),
                ('issued_by', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='+', to=settings.AUTH_USER_MODEL)),
                ('reader', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='physical_loans', to=settings.AUTH_USER_MODEL)),
                ('returned_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='+', to=settings.AUTH_USER_MODEL)),
                ('rule', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='circulation.lendingrule')),
            ],
            options={
                'permissions': (('manage_physical_loans', 'Registar empréstimos e devoluções físicas'),),
            },
        ),
        migrations.CreateModel(
            name='Renewal',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('recorded_at', models.DateTimeField(auto_now_add=True)),
                ('previous_due', models.DateField()),
                ('new_due', models.DateField()),
                ('loan', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='renewals', to='circulation.physicalloan')),
                ('operator', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ('recorded_at', 'pk'),
            },
        ),
        migrations.AddConstraint(
            model_name='lendingrule',
            constraint=models.CheckConstraint(condition=models.Q(('days__gt', 0), ('max_open__gt', 0)), name='valid_physical_limits'),
        ),
        migrations.AddIndex(
            model_name='physicalloan',
            index=models.Index(fields=['reader', 'returned_at'], name='physical_reader_open'),
        ),
        migrations.AddIndex(
            model_name='physicalloan',
            index=models.Index(condition=models.Q(('returned_at__isnull', True)), fields=['due'], name='physical_open_due'),
        ),
        migrations.AddConstraint(
            model_name='physicalloan',
            constraint=models.UniqueConstraint(condition=models.Q(('returned_at__isnull', True)), fields=('copy',), name='one_open_physical_loan'),
        ),
        migrations.AddConstraint(
            model_name='physicalloan',
            constraint=models.CheckConstraint(condition=models.Q(('days__gt', 0), ('due__gte', models.F('initial_due'))), name='physical_due_order'),
        ),
        migrations.AddConstraint(
            model_name='physicalloan',
            constraint=models.CheckConstraint(condition=models.Q(models.Q(('returned_at__isnull', True), ('returned_by__isnull', True)), models.Q(('returned_at__gte', models.F('issued_at')), ('returned_at__isnull', False), ('returned_by__isnull', False)), _connector='OR'), name='consistent_physical_return'),
        ),
        migrations.AddConstraint(
            model_name='renewal',
            constraint=models.CheckConstraint(condition=models.Q(('new_due__gt', models.F('previous_due'))), name='physical_renewal_extends'),
        ),
        migrations.AddConstraint(
            model_name='renewal',
            constraint=models.UniqueConstraint(fields=('loan', 'previous_due'), name='single_physical_renewal_per_due'),
        ),
    ]
