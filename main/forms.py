from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.utils.safestring import mark_safe
from .models import Post, Comment, Tag

DESCRIPTION_HELP_TEXT=mark_safe(
    'Supports Markdown: <strong>bold</strong>, <em>italic</em>, <code>inline code</code>, '
    'and <code>[links](url)</code>. Also: <code># headings</code>, '
    '<code>- list items</code>, and <code>``` fenced code blocks ```</code>.'
)


class RegisterForm(UserCreationForm):
    class Meta:
        model=User
        fields=['username','email']

class PostForm(forms.ModelForm):
    tags_input=forms.CharField(
        required=False,
        label='Tags',
        help_text='Comma-separated, e.g. django, tutorial, webdev',
    )

    class Meta:
        model=Post
        fields=['title','description','category','image']
        help_texts={
            'description':DESCRIPTION_HELP_TEXT,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.fields['tags_input'].initial=', '.join(
                self.instance.tags.values_list('name', flat=True)
            )

    def clean_image(self):
        image=self.cleaned_data.get('image')
        if image and image.size > 5 * 1024 * 1024:
            raise forms.ValidationError('Image file too large (max 5MB).')
        return image

    def save_tags(self, post):
        names=[name.strip() for name in self.cleaned_data.get('tags_input','').split(',') if name.strip()]
        tags=[Tag.objects.get_or_create(name=name)[0] for name in names]
        post.tags.set(tags)

class CommentForm(forms.ModelForm):
    class Meta:
        model=Comment
        fields=['content']
