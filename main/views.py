from django.shortcuts import render,redirect,get_object_or_404
from django.contrib.auth import logout, login, authenticate
from django.contrib.auth.decorators import login_required, permission_required
from django.views.decorators.http import require_POST
from django.core.paginator import Paginator, PageNotAnInteger, EmptyPage
from django.db.models import Q, Count, Exists, OuterRef
from .forms import RegisterForm, PostForm, CommentForm
from .models import Post, Category, Like, Tag

# Create your views here.

@login_required(login_url='/login')
def home(request):
    if request.method=="POST":
        post_id=request.POST.get('post-id')
        post=Post.objects.filter(id=post_id, author=request.user).first()
        if post:
            post.delete()
        return redirect('home')

    user_like=Like.objects.filter(post=OuterRef('pk'), user=request.user)
    posts=Post.objects.select_related('author','category').annotate(
        comment_count=Count('comments', distinct=True),
        like_count=Count('likes', distinct=True),
        liked_by_user=Exists(user_like),
    ).order_by('-created_at')

    q=request.GET.get('q','')
    if q:
        posts=posts.filter(Q(title__icontains=q) | Q(description__icontains=q))

    category_id=request.GET.get('category','')
    if category_id:
        posts=posts.filter(category_id=category_id)

    tag_name=request.GET.get('tag','')
    if tag_name:
        posts=posts.filter(tags__name=tag_name)

    paginator=Paginator(posts, 10)
    try:
        posts=paginator.page(request.GET.get('page'))
    except PageNotAnInteger:
        posts=paginator.page(1)
    except EmptyPage:
        posts=paginator.page(paginator.num_pages)

    return render(request,'main/home.html',{
        'posts':posts,
        'categories':Category.objects.all(),
        'all_tags':Tag.objects.all(),
        'q':q,
        'selected_category':category_id,
        'selected_tag':tag_name,
    })

@login_required(login_url='/login')
def post_detail(request, pk):
    post=get_object_or_404(Post, pk=pk)
    is_htmx=request.headers.get('HX-Request')=='true'

    if request.method=="POST":
        form=CommentForm(request.POST)
        if form.is_valid():
            comment=form.save(commit=False)
            comment.post=post
            comment.author=request.user
            comment.save()
            if is_htmx:
                comments=post.comments.select_related('author').order_by('-created_at')
                return render(request,'main/partials/comment_form_response.html',{
                    'post':post,
                    'comments':comments,
                    'form':CommentForm(),
                })
            return redirect('post_detail', pk=post.pk)
        elif is_htmx:
            comments=post.comments.select_related('author').order_by('-created_at')
            return render(request,'main/partials/comment_form_response.html',{
                'post':post,
                'comments':comments,
                'form':form,
            })
    else:
        form=CommentForm()

    comments=post.comments.select_related('author').order_by('-created_at')
    liked=post.likes.filter(user=request.user).exists()
    return render(request,'main/post_detail.html',{
        'post':post,
        'comments':comments,
        'form':form,
        'liked':liked,
        'like_count':post.likes.count(),
    })

@login_required(login_url='/login')
@require_POST
def toggle_like(request, pk):
    post=get_object_or_404(Post, pk=pk)
    like,created=Like.objects.get_or_create(post=post, user=request.user)
    if not created:
        like.delete()
    liked=created

    if request.headers.get('HX-Request')=='true':
        return render(request,'main/partials/like_button_inner.html',{
            'post':post,
            'liked':liked,
            'like_count':post.likes.count(),
        })
    return redirect('post_detail', pk=post.pk)

@login_required(login_url='/login')
def create_post(request):
    if request.method=="POST":
        form=PostForm(request.POST, request.FILES)
        if form.is_valid():
            post=form.save(commit=False)
            post.author=request.user
            post.save()
            form.save_tags(post)
            return redirect('home')
    else:
        form=PostForm()

    return render(request,'main/create_post.html',{'form':form})

@login_required(login_url='/login')
def edit_post(request, pk):
    post=get_object_or_404(Post, pk=pk, author=request.user)
    if request.method=="POST":
        form=PostForm(request.POST, request.FILES, instance=post)
        if form.is_valid():
            form.save()
            form.save_tags(post)
            return redirect('post_detail', pk=post.pk)
    else:
        form=PostForm(instance=post)

    return render(request,'main/create_post.html',{'form':form,'post':post})


def logout_view(request):
    logout(request)
    return redirect('login')

def sign_up(request):
    if request.method=='POST':
        form=RegisterForm(request.POST)
        if form.is_valid():
            user=form.save()
            login(request, user)
            return redirect('home')
    else:
        form=RegisterForm()
        
    return render(request,'registration/sign_up.html',{'form':form})
    
