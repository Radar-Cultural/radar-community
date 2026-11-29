"""One transaction/lock order for catalog changes and their durable consumer notices."""

from functools import wraps

from django.db import router, transaction


def serialized_catalog_write(method):
    @wraps(method)
    def guarded(instance, *args, **kwargs):
        from .models import lock_event_writes

        using = kwargs.get('using') or router.db_for_write(type(instance), instance=instance)
        with transaction.atomic(using=using):
            lock_event_writes(using=using)
            return method(instance, *args, **kwargs)

    guarded.alters_data = True
    return guarded
