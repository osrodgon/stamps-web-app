from django.db import models

class Location(models.Model):
    """
    Represents a physical or logical location where stamps are stored.

    Examples include albums, stockbooks, or display cases.

    Attributes:
        name (CharField): The unique name of the location.
    """
    #: The label in English. `name` stays the Spanish one, as in every other
    #: lookup of the catalogue; the screens pick by the active language and fall
    #: back to `name` when this is empty.
    name_en = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text="English label; empty means the Spanish one is used.",
    )
    name = models.CharField(max_length=100, unique=True, help_text="The name of the location (e.g., 'Album 1', 'Stockbook').")
    class Meta:
        verbose_name = "Location"
        verbose_name_plural = "Locations"

    def __str__(self):
        return self.name
