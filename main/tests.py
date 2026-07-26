from django.test import TestCase
from django.contrib.auth.models import User
from django.urls import reverse
from django.db import IntegrityError, transaction

from .models import Category, Tag, Post, Comment, Like
from .forms import PostForm, CommentForm
from .templatetags.blog_extras import markdownify


class ModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='alice', password='pass12345')
        self.category = Category.objects.create(name='Tech')
        self.post = Post.objects.create(author=self.user, title='Hello', description='World', category=self.category)

    def test_post_str(self):
        self.assertEqual(str(self.post), 'Hello\nWorld')

    def test_category_str(self):
        self.assertEqual(str(self.category), 'Tech')

    def test_like_unique_constraint(self):
        Like.objects.create(post=self.post, user=self.user)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Like.objects.create(post=self.post, user=self.user)


class ViewTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username='owner', password='pass12345')
        self.other = User.objects.create_user(username='other', password='pass12345')
        self.category = Category.objects.create(name='Tech')
        self.post = Post.objects.create(author=self.owner, title='Django tips', description='Use querysets wisely', category=self.category)

    def test_home_requires_login(self):
        response = self.client.get(reverse('home'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login', response.url)

    def test_owner_can_delete_own_post(self):
        self.client.login(username='owner', password='pass12345')
        response = self.client.post(reverse('home'), {'post-id': self.post.id})
        self.assertRedirects(response, reverse('home'))
        self.assertFalse(Post.objects.filter(id=self.post.id).exists())

    def test_other_user_cannot_delete_post(self):
        self.client.login(username='other', password='pass12345')
        response = self.client.post(reverse('home'), {'post-id': self.post.id})
        self.assertRedirects(response, reverse('home'))
        self.assertTrue(Post.objects.filter(id=self.post.id).exists())

    def test_delete_missing_post_id_does_not_crash(self):
        self.client.login(username='owner', password='pass12345')
        response = self.client.post(reverse('home'), {})
        self.assertRedirects(response, reverse('home'))

    def test_delete_nonexistent_post_id_does_not_crash(self):
        self.client.login(username='owner', password='pass12345')
        response = self.client.post(reverse('home'), {'post-id': 999999})
        self.assertRedirects(response, reverse('home'))

    def test_search_filters_posts(self):
        Post.objects.create(author=self.owner, title='Cooking basics', description='How to boil an egg')
        self.client.login(username='owner', password='pass12345')
        response = self.client.get(reverse('home'), {'q': 'Django'})
        self.assertContains(response, 'Django tips')
        self.assertNotContains(response, 'Cooking basics')

    def test_category_filter(self):
        other_category, _ = Category.objects.get_or_create(name='Food')
        Post.objects.create(author=self.owner, title='Cooking basics', description='How to boil an egg', category=other_category)
        self.client.login(username='owner', password='pass12345')
        response = self.client.get(reverse('home'), {'category': self.category.id})
        self.assertContains(response, 'Django tips')
        self.assertNotContains(response, 'Cooking basics')

    def test_pagination_out_of_range_page_does_not_crash(self):
        self.client.login(username='owner', password='pass12345')
        response = self.client.get(reverse('home'), {'page': 999})
        self.assertEqual(response.status_code, 200)

    def test_pagination_non_integer_page_does_not_crash(self):
        self.client.login(username='owner', password='pass12345')
        response = self.client.get(reverse('home'), {'page': 'abc'})
        self.assertEqual(response.status_code, 200)

    def test_post_detail_shows_comments(self):
        Comment.objects.create(post=self.post, author=self.other, content='Nice post!')
        self.client.login(username='owner', password='pass12345')
        response = self.client.get(reverse('post_detail', args=[self.post.id]))
        self.assertContains(response, 'Nice post!')

    def test_comment_requires_login(self):
        response = self.client.post(reverse('post_detail', args=[self.post.id]), {'content': 'Hi'})
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Comment.objects.filter(content='Hi').exists())

    def test_comment_creation(self):
        self.client.login(username='other', password='pass12345')
        response = self.client.post(reverse('post_detail', args=[self.post.id]), {'content': 'Great read'})
        self.assertRedirects(response, reverse('post_detail', args=[self.post.id]))
        self.assertTrue(Comment.objects.filter(content='Great read', author=self.other).exists())

    def test_comment_rejects_blank_content(self):
        self.client.login(username='other', password='pass12345')
        response = self.client.post(reverse('post_detail', args=[self.post.id]), {'content': ''})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Comment.objects.filter(post=self.post).exists())

    def test_toggle_like_is_post_only(self):
        self.client.login(username='other', password='pass12345')
        response = self.client.get(reverse('toggle_like', args=[self.post.id]))
        self.assertEqual(response.status_code, 405)

    def test_toggle_like_is_idempotent_toggle(self):
        self.client.login(username='other', password='pass12345')
        self.client.post(reverse('toggle_like', args=[self.post.id]))
        self.assertEqual(Like.objects.filter(post=self.post, user=self.other).count(), 1)
        self.client.post(reverse('toggle_like', args=[self.post.id]))
        self.assertEqual(Like.objects.filter(post=self.post, user=self.other).count(), 0)


class FormTests(TestCase):
    def test_post_form_valid_without_category(self):
        form = PostForm(data={'title': 'New post', 'description': 'Some text'})
        self.assertTrue(form.is_valid())

    def test_comment_form_rejects_blank_content(self):
        form = CommentForm(data={'content': ''})
        self.assertFalse(form.is_valid())

    def test_post_form_save_tags_parses_and_dedupes(self):
        post = Post.objects.create(author=User.objects.create_user(username='tagger', password='pass12345'), title='T', description='D')
        form = PostForm(data={'title': 'T', 'description': 'D', 'tags_input': 'Django, django, webdev, '})
        self.assertTrue(form.is_valid())
        form.save_tags(post)
        self.assertEqual(set(post.tags.values_list('name', flat=True)), {'Django', 'django', 'webdev'})

    def test_post_form_prefills_tags_input_on_edit(self):
        user = User.objects.create_user(username='tagger2', password='pass12345')
        post = Post.objects.create(author=user, title='T', description='D')
        post.tags.set([Tag.objects.create(name='alpha'), Tag.objects.create(name='beta')])
        form = PostForm(instance=post)
        self.assertIn('alpha', form.fields['tags_input'].initial)
        self.assertIn('beta', form.fields['tags_input'].initial)


class EditPostTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username='owner2', password='pass12345')
        self.other = User.objects.create_user(username='other2', password='pass12345')
        self.post = Post.objects.create(author=self.owner, title='Original title', description='Original body')

    def test_owner_can_view_edit_form(self):
        self.client.login(username='owner2', password='pass12345')
        response = self.client.get(reverse('edit_post', args=[self.post.id]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Original title')

    def test_other_user_gets_404_on_edit(self):
        self.client.login(username='other2', password='pass12345')
        response = self.client.get(reverse('edit_post', args=[self.post.id]))
        self.assertEqual(response.status_code, 404)

    def test_anonymous_redirected_from_edit(self):
        response = self.client.get(reverse('edit_post', args=[self.post.id]))
        self.assertEqual(response.status_code, 302)

    def test_owner_can_update_post(self):
        self.client.login(username='owner2', password='pass12345')
        response = self.client.post(reverse('edit_post', args=[self.post.id]), {
            'title': 'Updated title',
            'description': 'Updated body',
            'tags_input': 'updated-tag',
        })
        self.assertRedirects(response, reverse('post_detail', args=[self.post.id]))
        self.post.refresh_from_db()
        self.assertEqual(self.post.title, 'Updated title')
        self.assertEqual(self.post.description, 'Updated body')
        self.assertTrue(self.post.tags.filter(name='updated-tag').exists())

    def test_other_user_cannot_update_post(self):
        self.client.login(username='other2', password='pass12345')
        response = self.client.post(reverse('edit_post', args=[self.post.id]), {
            'title': 'Hacked title',
            'description': 'Hacked body',
        })
        self.assertEqual(response.status_code, 404)
        self.post.refresh_from_db()
        self.assertEqual(self.post.title, 'Original title')


class TagFilterTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username='owner3', password='pass12345')
        self.tagged_post = Post.objects.create(author=self.owner, title='Tagged post', description='Body')
        self.tagged_post.tags.set([Tag.objects.create(name='python')])
        self.untagged_post = Post.objects.create(author=self.owner, title='Untagged post', description='Body')

    def test_home_filters_by_tag(self):
        self.client.login(username='owner3', password='pass12345')
        response = self.client.get(reverse('home'), {'tag': 'python'})
        self.assertContains(response, 'Tagged post')
        self.assertNotContains(response, 'Untagged post')


class MarkdownFilterTests(TestCase):
    def test_renders_basic_formatting(self):
        html = markdownify('**bold** and *italic*')
        self.assertIn('<strong>bold</strong>', html)
        self.assertIn('<em>italic</em>', html)

    def test_strips_disallowed_tags_and_scripts(self):
        html = markdownify('Hello <script>alert("xss")</script> world')
        self.assertNotIn('<script', html)
        self.assertNotIn('</script>', html)

    def test_strips_disallowed_attributes(self):
        html = markdownify('<a href="https://example.com" onclick="alert(1)">link</a>')
        self.assertNotIn('onclick', html)

    def test_empty_input_returns_empty_string(self):
        self.assertEqual(markdownify(''), '')
