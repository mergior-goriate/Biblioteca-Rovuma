from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('catalog', '0010_scientificharvest_scientificrecord'),
    ]

    operations = [
        migrations.AddField(
            model_name='author',
            name='affiliation',
            field=models.CharField(blank=True, max_length=200, verbose_name='Afiliação institucional'),
        ),
        migrations.AddField(
            model_name='author',
            name='orcid',
            field=models.CharField(blank=True, max_length=19, null=True, unique=True, verbose_name='ORCID'),
        ),
        migrations.AddField(
            model_name='edition',
            name='advisor',
            field=models.CharField(blank=True, max_length=200, verbose_name='Orientação científica'),
        ),
        migrations.AddField(
            model_name='edition',
            name='duration',
            field=models.DurationField(blank=True, help_text='Horas, minutos e segundos (HH:MM:SS).', null=True, verbose_name='Duração'),
        ),
        migrations.AddField(
            model_name='edition',
            name='event',
            field=models.CharField(blank=True, max_length=200, verbose_name='Congresso ou evento'),
        ),
        migrations.AddField(
            model_name='edition',
            name='extent',
            field=models.CharField(blank=True, max_length=200, verbose_name='Descrição física ou suporte'),
        ),
        migrations.AddField(
            model_name='edition',
            name='programme',
            field=models.CharField(blank=True, max_length=200, verbose_name='Curso ou programa'),
        ),
        migrations.AddField(
            model_name='edition',
            name='scale',
            field=models.CharField(blank=True, max_length=80, verbose_name='Escala cartográfica'),
        ),
        migrations.AddField(
            model_name='edition',
            name='series',
            field=models.CharField(blank=True, max_length=200, verbose_name='Série ou fundo documental'),
        ),
        migrations.AddField(
            model_name='work',
            name='class_code',
            field=models.CharField(blank=True, db_index=True, max_length=80, verbose_name='Código de classificação'),
        ),
        migrations.AddField(
            model_name='work',
            name='classification',
            field=models.CharField(blank=True, choices=[('CDU', 'CDU · Decimal Universal'), ('CDD', 'CDD · Decimal de Dewey'), ('LCC', 'LCC · Library of Congress'), ('local', 'Sistema local')], max_length=10, verbose_name='Sistema de classificação'),
        ),
        migrations.AlterField(
            model_name='work',
            name='kind',
            field=models.CharField(choices=[('book', 'Livro'), ('ebook', 'E-book'), ('manual', 'Manual'), ('encyclopedia', 'Enciclopédia'), ('dictionary', 'Dicionário'), ('journal', 'Revista científica'), ('periodical', 'Periódico'), ('newspaper', 'Jornal'), ('manuscript', 'Manuscrito'), ('thesis', 'Trabalho académico'), ('doctorate', 'Tese de doutoramento'), ('masters', 'Dissertação de mestrado'), ('monograph', 'Monografia'), ('article', 'Artigo'), ('scientific_article', 'Artigo científico'), ('report', 'Relatório científico'), ('proceedings', 'Actas de congresso'), ('institutional', 'Documento institucional'), ('map', 'Mapa'), ('atlas', 'Colecção de mapas (atlas)'), ('multimedia', 'Recurso multimédia'), ('teaching', 'Material didáctico'), ('archive', 'Arquivo histórico'), ('special_collection', 'Colecção especial'), ('other', 'Outro')], default='book', max_length=20),
        ),
    ]
