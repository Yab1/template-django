import pytest

from core.common.services import model_update
from core.cookbook.models import Recipe
from core.users.models import User


def _user(*, username: str, email: str, phone: int) -> User:
    return User.objects.create_user(
        username=username,
        email=email,
        password="NotAWeakPassw0rd!",
        phone_number=phone,
    )


@pytest.mark.django_db
class ModelUpdateTests:
    def test_updates_only_listed_fields_present_in_data(self):
        owner = _user(username="mu_a", email="mu_a@example.com", phone=251911000301)
        recipe = Recipe(
            title="Original",
            body="Body",
            created_by=owner,
            updated_by=owner,
        )
        recipe.full_clean()
        recipe.save()

        updated, has_updated = model_update(
            instance=recipe,
            fields=["title", "body"],
            data={"title": "Changed", "metadata": {"ignored": True}},
        )

        assert has_updated is True
        assert updated.title == "Changed"
        assert updated.body == "Body"
        recipe.refresh_from_db()
        assert recipe.title == "Changed"

    def test_skips_when_value_unchanged(self):
        owner = _user(username="mu_b", email="mu_b@example.com", phone=251911000302)
        recipe = Recipe(
            title="Same",
            body="",
            created_by=owner,
            updated_by=owner,
        )
        recipe.full_clean()
        recipe.save()
        before = recipe.updated_at

        updated, has_updated = model_update(
            instance=recipe,
            fields=["title"],
            data={"title": "Same"},
        )

        assert has_updated is False
        assert updated.updated_at == before

    def test_rejects_unknown_field_name(self):
        owner = _user(username="mu_c", email="mu_c@example.com", phone=251911000303)
        recipe = Recipe(
            title="X",
            created_by=owner,
            updated_by=owner,
        )
        recipe.full_clean()
        recipe.save()

        with pytest.raises(AssertionError):
            model_update(
                instance=recipe,
                fields=["not_a_field"],
                data={"not_a_field": "nope"},
            )
