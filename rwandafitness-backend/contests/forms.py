from django import forms

from .models import (
    Contest,
    Question,
    QuestionTranslation,
    Choice,
    ChoiceTranslation,
)


# =========================================================
# TRANSLATION HELPERS
# =========================================================

def get_translation(instance, language):
    if not instance.pk:
        return None

    return instance.translations.filter(
        language=language
    ).first()


# =========================================================
# QUESTION FORM
# =========================================================

class QuestionAdminForm(forms.ModelForm):

    text_rw = forms.CharField(
        label="Question (Kinyarwanda)",
        widget=forms.Textarea(attrs={"rows": 3}),
        required=True,
    )

    explanation_rw = forms.CharField(
        label="Explanation (Kinyarwanda)",
        widget=forms.Textarea(attrs={"rows": 3}),
        required=False,
    )

    class Meta:
        model = Question
        fields = "__all__"

        labels = {
            "text": "Question (English)",
            "explanation": "Explanation (English)",
        }

        widgets = {
            "text": forms.Textarea(attrs={"rows": 3}),
            "explanation": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        translation = get_translation(
            self.instance,
            "rw",
        )

        if translation:
            self.fields["text_rw"].initial = (
                translation.text
            )

            self.fields["explanation_rw"].initial = (
                translation.explanation
            )

    def clean_contest(self):
        contest = self.cleaned_data["contest"]

        if contest.status != Contest.Status.DRAFT:
            raise forms.ValidationError(
                "Questions can only be edited "
                "in draft contests."
            )

        if self.instance.pk:
            original = Question.objects.select_related(
                "contest",
            ).get(
                pk=self.instance.pk,
            )

            if original.contest.status != Contest.Status.DRAFT:
                raise forms.ValidationError(
                    "Published questions cannot be moved "
                    "or modified."
                )

            if original.contest_id != contest.pk:
                raise forms.ValidationError(
                    "Existing questions cannot be moved "
                    "to another contest."
                )

        return contest

    def save_translations(self):
        QuestionTranslation.objects.update_or_create(
            question=self.instance,
            language="en",
            defaults={
                "text": self.cleaned_data["text"],
                "explanation": self.cleaned_data[
                    "explanation"
                ],
            },
        )

        QuestionTranslation.objects.update_or_create(
            question=self.instance,
            language="rw",
            defaults={
                "text": self.cleaned_data["text_rw"],
                "explanation": self.cleaned_data[
                    "explanation_rw"
                ],
            },
        )


# =========================================================
# CHOICE FORM
# =========================================================

class ChoiceAdminForm(forms.ModelForm):

    text_rw = forms.CharField(
        label="Kinyarwanda",
        max_length=500,
        required=True,
    )

    class Meta:
        model = Choice
        fields = "__all__"

        labels = {
            "text": "English",
        }

        widgets = {
            "text": forms.TextInput(
                attrs={"size": 40}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        translation = get_translation(
            self.instance,
            "rw",
        )

        if translation:
            self.fields["text_rw"].initial = (
                translation.text
            )

    def clean(self):
        cleaned_data = super().clean()

        question = cleaned_data.get("question")

        # The parent question may not have a contest yet
        # when its admin form contains validation errors.
        if (
            question is not None
            and question.contest_id is not None
            and question.contest.status
            != Contest.Status.DRAFT
        ):
            raise forms.ValidationError(
                "Choices can only be edited "
                "in draft contests."
            )

        if self.instance.pk:
            original = Choice.objects.select_related(
                "question__contest"
            ).get(pk=self.instance.pk)

            if (
                original.question.contest.status
                != Contest.Status.DRAFT
            ):
                raise forms.ValidationError(
                    "Published choices cannot be modified."
                )

        return cleaned_data

    def save_translations(self):
        ChoiceTranslation.objects.update_or_create(
            choice=self.instance,
            language="en",
            defaults={
                "text": self.cleaned_data["text"],
            },
        )

        ChoiceTranslation.objects.update_or_create(
            choice=self.instance,
            language="rw",
            defaults={
                "text": self.cleaned_data["text_rw"],
            },
        )


# =========================================================
# CHOICE INLINE FORMSET
# =========================================================

class ChoiceInlineFormSet(forms.BaseInlineFormSet):

    def clean(self):
        super().clean()

        if any(self.errors):
            return

        if (
            self.instance.contest_id
            and self.instance.contest.status
            != Contest.Status.DRAFT
        ):
            raise forms.ValidationError(
                "Published questions cannot be modified."
            )

        active_forms = [
            form
            for form in self.forms
            if form.cleaned_data
            and not form.cleaned_data.get("DELETE")
        ]

        if len(active_forms) < 2:
            raise forms.ValidationError(
                "A question must have at least two choices."
            )

        correct_count = sum(
            1
            for form in active_forms
            if form.cleaned_data.get("is_correct")
        )

        if correct_count != 1:
            raise forms.ValidationError(
                "Exactly one choice must be correct."
            )

        orders = [
            form.cleaned_data.get("display_order")
            for form in active_forms
        ]

        if len(orders) != len(set(orders)):
            raise forms.ValidationError(
                "Each choice must have a unique display order."
            )