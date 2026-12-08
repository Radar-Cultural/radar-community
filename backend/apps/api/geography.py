"""Database expression shared by bounded geographic discovery queries."""

from django.db.models import F, FloatField, Value
from django.db.models.functions import ACos, Cast, Cos, Greatest, Least, Radians, Sin

EARTH_RADIUS_KM = 6371.0088


def distance_km_expression(lat, lon):
    place_lat = Radians(Cast(F('place__latitude'), FloatField()))
    place_lon = Radians(Cast(F('place__longitude'), FloatField()))
    latitude = Radians(Value(lat))
    longitude = Radians(Value(lon))
    cosine = Cos(latitude) * Cos(place_lat) * Cos(place_lon - longitude) + Sin(latitude) * Sin(
        place_lat
    )
    return Value(EARTH_RADIUS_KM) * ACos(Least(Value(1.0), Greatest(Value(-1.0), cosine)))
