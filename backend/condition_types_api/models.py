from django.db import models

# Create your models here.
class ConditionType(models.Model):
    """Represents the condition of a stamp.

    This model serves as a lookup table for the various physical conditions
    a stamp can be in (e.g., "Mint", "Used", "Damaged").

    Attributes:
        name (CharField): The unique name of the condition type.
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
    name = models.CharField(
        max_length=100,
        unique=True,
        help_text="The name of the condition type (e.g., 'New', 'Used', 'Refurbished')."
    )

    class Meta:
        verbose_name = "Condition Type"
        verbose_name_plural = "Condition Types"

    def __str__(self):
        return self.name