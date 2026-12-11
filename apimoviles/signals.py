from django.core.cache import caches
from django.db import transaction
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .models import HistoriaExito, Producto, Programa


def invalidate_catalog_cache():
    caches['catalog'].clear()


@receiver(
    (post_save, post_delete),
    sender=Producto,
    dispatch_uid='apimoviles.invalidate_product_cache',
)
@receiver(
    (post_save, post_delete),
    sender=Programa,
    dispatch_uid='apimoviles.invalidate_program_cache',
)
@receiver(
    (post_save, post_delete),
    sender=HistoriaExito,
    dispatch_uid='apimoviles.invalidate_success_story_cache',
)
def invalidate_catalog_cache_on_change(sender, **kwargs):
    transaction.on_commit(invalidate_catalog_cache)
