from django.core.exceptions import ValidationError
from django.db import models
from .utils.video import get_embed_url


# Create your models here.
class Works(models.Model):
    name = models.CharField('Имя', max_length=100, primary_key=True)
    title = models.CharField('Название работы', max_length=500, blank=True)
    description = models.TextField('Описание', blank=True)
    url = models.CharField('Ссылка на видео', max_length=500, blank=True)
    background = models.ImageField('Путь к фоновому изображению', upload_to='images/banners/backgrounds/')
    foreground = models.ImageField('Путь к переднему изображению', upload_to='images/banners/foregrounds/')
    created_at = models.DateTimeField('Дата добавления', auto_now_add=True)
    is_pinned = models.BooleanField('Закрепить сверху', default=False, db_index=True)
    order = models.PositiveIntegerField(default=0, db_index=True)
    more_videos = models.BooleanField('Много видео', default=False)

    def clean(self):
        super().clean()
        if self.name in {"admin", ".", ".."} or any(c in (self.name or "") for c in '/\\"<>'):
            raise ValidationError({"name": "Укажите допустимое имя для адреса работы."})
        if self.url and not get_embed_url(self.url):
            raise ValidationError({"url": "Укажите полную ссылку на видео."})

    def __str__(self):
        return self.name

    class Meta:
        verbose_name = 'работу'
        verbose_name_plural = 'Работы'
        ordering = ['order']


class Videos(models.Model):
    ORIENTATION_CHOICES = (
        ('landscape', 'Горизонтальное'),
        ('portrait', 'Вертикальное')
    )

    work = models.ForeignKey(Works, verbose_name='Работа', related_name='videos', on_delete=models.CASCADE)
    url = models.CharField('Ссылка на видео', max_length=500, blank=True)
    title = models.CharField('Название', max_length=200, blank=True)
    orientation = models.CharField('Ориентация', max_length=20, choices=ORIENTATION_CHOICES, default='landscape')
    preview = models.ImageField(
        'Кастомное превью',
        upload_to='video_previews/',
        blank=True,
        null=True
    )
    order = models.IntegerField('Порядок вывода', default=0)

    def __str__(self):
        return self.title or self.url

    class Meta:
        verbose_name = 'видео'
        verbose_name_plural = 'Видео'
        ordering = ['order']

    def clean(self):
        super().clean()
        if not self.embed_url():
            raise ValidationError({"url": "Укажите полную ссылку на видео."})

    def embed_url(self):
        return get_embed_url(self.url)



class Highlights(models.Model):
    work = models.ForeignKey(Works, models.PROTECT, verbose_name='Работа')
    photo = models.ImageField('Путь к фото', upload_to='images/highlights/')
    created_at = models.DateTimeField('Дата добавления', auto_now_add=True)

    def __str__(self):
        return f'{self.work} {self.created_at}'

    class Meta:
        verbose_name = 'кадр'
        verbose_name_plural = 'Кадры'
        ordering = ['work', '-created_at']


class ShowReels(models.Model):
    video = models.FileField('Путь к видео', upload_to='videos/showreels/', blank=True, null=True)
    preview = models.ImageField('Путь к превью', upload_to='images/showreels/', blank=True, null=True)
    url = models.URLField('Ссылка на видео (альтернативный вариант)', blank=True, null=True)
    created_at = models.DateTimeField('Дата добавления', auto_now_add=True)

    def clean(self):
        super().clean()
        if not self.video and not self.url:
            raise ValidationError("Загрузите видео или укажите ссылку на шоурил.")
        if self.url and not get_embed_url(self.url):
            raise ValidationError({"url": "Укажите полную ссылку на видео."})

    def __str__(self):
        return f'{self.video if not self.url else self.url} {self.created_at}'

    class Meta:
        verbose_name = 'шоурил'
        verbose_name_plural = 'Шоурилы'
        ordering = ['-created_at']


class Config(models.Model):
    acvite_showreel = models.ForeignKey(ShowReels, models.PROTECT, verbose_name='Активный шоурил')

    def __str__(self):
        return "Управление сайтом"

    class Meta:
        verbose_name = 'управление сайтом'
        verbose_name_plural = 'Управление сайтом'
