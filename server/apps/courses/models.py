"""
Course models with approval workflow.
"""

from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone
from apps.accounts.models import User
import uuid
from typing import TYPE_CHECKING
from .storage import PrivateAudioStorage
from .validators import validate_audio_file

if TYPE_CHECKING:
    from django.db.models.manager import RelatedManager
    from .models import Section
    from apps.enrollments.models import Enrollment


class CourseStatus(models.TextChoices):
    """Course status choices."""

    DRAFT = "DRAFT", "Draft"
    PENDING = "PENDING", "Pending Review"
    APPROVED = "APPROVED", "Approved"
    PUBLISHED = "PUBLISHED", "Published"
    REJECTED = "REJECTED", "Rejected"


class DifficultyLevel(models.TextChoices):
    """Course difficulty level choices."""

    BEGINNER = "BEGINNER", "Beginner"
    INTERMEDIATE = "INTERMEDIATE", "Intermediate"
    ADVANCED = "ADVANCED", "Advanced"


class DeliveryMode(models.TextChoices):
    """Course delivery mode choices."""

    ONLINE = "ONLINE", "Online"
    OFFLINE = "OFFLINE", "Offline"
    BOTH = "BOTH", "Both Online & Offline"


class Category(models.Model):
    """Course category model."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    icon = models.CharField(max_length=50, blank=True, help_text="Icon class or emoji")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "categories"
        verbose_name = "Category"
        verbose_name_plural = "Categories"
        ordering = ["name"]

    def __str__(self):
        return self.name


class Course(models.Model):
    """Course model with approval workflow."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    # Basic Information
    title = models.CharField(max_length=200, db_index=True)
    slug = models.SlugField(max_length=200, unique=True, db_index=True)
    description = models.TextField()
    short_description = models.CharField(max_length=500)

    # Instructor
    instructor = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="courses",
        limit_choices_to={"role": "INSTRUCTOR"},
    )
    coordinators = models.ManyToManyField(
        User,
        related_name="coordinated_courses",
        blank=True,
        limit_choices_to={"role": "INSTRUCTOR"},
        help_text="Additional instructors assigned as course coordinators",
    )

    # Category & Level
    category = models.ForeignKey(
        Category, on_delete=models.SET_NULL, null=True, related_name="courses"
    )
    difficulty_level = models.CharField(
        max_length=20, choices=DifficultyLevel.choices, default=DifficultyLevel.BEGINNER
    )
    delivery_mode = models.CharField(
        max_length=20,
        choices=DeliveryMode.choices,
        default=DeliveryMode.ONLINE,
        help_text="Is this course online, offline, or both?",
    )

    # Pricing
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0)],
        help_text="Course price in BDT (0 for free)",
    )
    is_free = models.BooleanField(default=False)

    # Media
    thumbnail = models.ImageField(
        upload_to="courses/thumbnails/", null=True, blank=True
    )
    preview_video = models.URLField(
        max_length=500, blank=True, help_text="Preview video URL"
    )

    # Course Details
    duration_hours = models.PositiveIntegerField(
        default=0, help_text="Estimated course duration in hours"
    )
    total_classes = models.PositiveIntegerField(
        default=0, help_text="Total number of classes/sessions"
    )
    requirements = models.TextField(
        blank=True, help_text="Prerequisites for the course"
    )
    learning_outcomes = models.TextField(help_text="What students will learn")
    target_audience = models.TextField(blank=True, help_text="Who this course is for")
    who_can_join = models.TextField(blank=True, help_text="Who can join this course")

    # Class Schedule Information
    class_starts = models.DateField(
        null=True, blank=True, help_text="Date when classes start"
    )
    admission_deadline = models.DateField(
        null=True, blank=True, help_text="Last date for admission"
    )
    schedule = models.TextField(
        blank=True, help_text="e.g., Saturday, Monday, Wednesday - 6:30PM to 9:00PM"
    )
    venue = models.CharField(
        max_length=255, blank=True, help_text="Class venue/location"
    )

    # Capacity Information
    total_seats = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
        help_text="Maximum number of students allowed",
    )
    available_seats = models.PositiveIntegerField(
        default=0, help_text="Number of seats currently available"
    )

    # Status & Approval
    status = models.CharField(
        max_length=20,
        choices=CourseStatus.choices,
        default=CourseStatus.DRAFT,
        db_index=True,
    )
    is_featured = models.BooleanField(default=False)
    featured_order = models.PositiveIntegerField(null=True, blank=True)

    # Admin Review
    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_courses",
        limit_choices_to={"role": "ADMIN"},
    )
    review_notes = models.TextField(blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    # Statistics
    enrollment_count = models.PositiveIntegerField(default=0)
    average_rating = models.DecimalField(
        max_digits=3,
        decimal_places=2,
        default=0,  # type: ignore
        validators=[MinValueValidator(0), MaxValueValidator(5)],
    )
    total_reviews = models.PositiveIntegerField(default=0)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "courses"
        verbose_name = "Course"
        verbose_name_plural = "Courses"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "is_free"]),
            models.Index(fields=["instructor", "status"]),
            models.Index(fields=["category", "status"]),
            models.Index(fields=["-enrollment_count"]),
            models.Index(fields=["-average_rating"]),
            models.Index(fields=["class_starts"]),
            models.Index(fields=["admission_deadline"]),
            models.Index(fields=["is_featured", "featured_order"]),
        ]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        """Auto-set is_free based on price and ensure available_seats doesn't exceed total_seats."""
        self.is_free = self.price == 0

        if self.status != CourseStatus.PUBLISHED and self.is_featured:
            self.is_featured = False
            self.featured_order = None
            if kwargs.get("update_fields") is not None:
                kwargs["update_fields"] = set(kwargs["update_fields"]) | {
                    "is_featured",
                    "featured_order",
                }

        # Ensure available_seats doesn't exceed total_seats
        if self.available_seats > self.total_seats:
            self.available_seats = self.total_seats

        # Ensure enrollment_count doesn't exceed total_seats
        if self.enrollment_count > self.total_seats:
            self.enrollment_count = self.total_seats

        super().save(*args, **kwargs)

    @property
    def is_published(self):
        """Check if course is published."""
        return self.status == CourseStatus.PUBLISHED

    @property
    def lesson_count(self):
        """Get total number of lessons."""
        return self.sections.aggregate(total=models.Sum("lessons__id"))["total"] or 0  # type: ignore

    @property
    def total_sections(self):
        """Count total number of sections."""
        return self.sections.count()  # type: ignore

    @property
    def is_admission_open(self):
        """Check if admission is still open."""
        if not self.admission_deadline:
            return True
        return self.admission_deadline >= timezone.now().date()

    @property
    def is_full(self):
        """Check if course is full."""
        return self.available_seats <= 0

    def decrease_available_seats(self, count=1):
        """Decrease available seats when a student enrolls."""
        if self.available_seats >= count:
            self.available_seats -= count
            self.save(update_fields=["available_seats"])
            return True
        return False

    def increase_available_seats(self, count=1):
        """Increase available seats when a student unenrolls."""
        self.available_seats = min(self.available_seats + count, self.total_seats)
        self.save(update_fields=["available_seats"])
        return True


class CourseAnnouncement(models.Model):
    """Course-specific announcement for enrolled students."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    course = models.ForeignKey(
        "Course",
        on_delete=models.CASCADE,
        related_name="announcements",
    )
    title = models.CharField(max_length=255)
    content = models.TextField()
    is_visible = models.BooleanField(default=True)
    start_date = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When to start showing the announcement",
    )
    end_date = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When to stop showing the announcement",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        related_name="course_announcements",
    )

    class Meta:
        db_table = "course_announcements"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.course.title} - {self.title}"

        super().save(*args, **kwargs)

    @property
    def is_published(self):
        """Check if course is published."""
        return self.status == CourseStatus.PUBLISHED  # type: ignore

    @property
    def lesson_count(self):
        """Get total number of lessons."""
        return self.sections.aggregate(total=models.Sum("lessons__id"))["total"] or 0  # type: ignore

    @property
    def total_sections(self):
        """Count total number of sections."""
        return self.sections.count()  # type: ignore

    @property
    def is_admission_open(self):
        """Check if admission is still open."""
        if not self.admission_deadline:  # type: ignore
            return True
        return self.admission_deadline >= timezone.now().date()  # type: ignore

    @property
    def is_full(self):
        """Check if course is full."""
        return self.available_seats <= 0

    def decrease_available_seats(self, count=1):
        """Decrease available seats when a student enrolls."""
        if self.available_seats >= count:
            self.available_seats -= count
            self.save(update_fields=["available_seats"])
            return True
        return False

    def increase_available_seats(self, count=1):
        """Increase available seats when a student unenrolls."""
        self.available_seats = min(self.available_seats + count, self.total_seats)  # type: ignore
        self.save(update_fields=["available_seats"])


class Section(models.Model):
    """Course section (module) model."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    course = models.ForeignKey(
        Course, on_delete=models.CASCADE, related_name="sections"
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "course_sections"
        verbose_name = "Section"
        verbose_name_plural = "Sections"
        ordering = ["course", "order"]
        unique_together = ["course", "order"]

    def __str__(self):
        return f"{self.course.title} - {self.title}"


class LessonType(models.TextChoices):
    """Lesson type choices."""

    VIDEO = "VIDEO", "Video"
    AUDIO = "AUDIO", "Audio"
    LIVE = "LIVE", "Live"
    TEXT = "TEXT", "Text/Article"
    QUIZ = "QUIZ", "Quiz"
    ASSIGNMENT = "ASSIGNMENT", "Assignment"
    RESOURCE = "RESOURCE", "Resource/Download"


class Lesson(models.Model):
    """Course lesson model."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    section = models.ForeignKey(
        Section, on_delete=models.CASCADE, related_name="lessons"
    )
    title = models.CharField(max_length=200)
    lesson_type = models.CharField(
        max_length=20, choices=LessonType.choices, default=LessonType.VIDEO
    )

    # Content
    content = models.TextField(blank=True, help_text="Text content or description")
    video_url = models.URLField(
        max_length=500, blank=True, help_text="Video URL (YouTube, Vimeo, etc.)"
    )
    video_duration = models.PositiveIntegerField(
        default=0, help_text="Video duration in seconds"
    )
    audio_file = models.FileField(
        upload_to="lessons/",
        storage=PrivateAudioStorage(),
        validators=[validate_audio_file],
        null=True,
        blank=True,
        help_text="Private audio file for enrolled students",
    )

    # Resources
    resources = models.FileField(
        upload_to="courses/resources/",
        null=True,
        blank=True,
        help_text="Downloadable resources",
    )

    # Settings
    is_preview = models.BooleanField(
        default=False, help_text="Allow preview without enrollment"
    )
    is_completed = models.BooleanField(
        default=False, help_text="Marked as completed by instructor"
    )
    order = models.PositiveIntegerField(default=0)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "lessons"
        verbose_name = "Lesson"
        verbose_name_plural = "Lessons"
        ordering = ["section", "order"]
        unique_together = ["section", "order"]

    def __str__(self):
        return f"{self.section.course.title} - {self.section.title} - {self.title}"

    @property
    def course(self):
        """Get the course this lesson belongs to."""
        return self.section.course


class Review(models.Model):
    """Course review and rating model."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="reviews")
    student = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="course_reviews"
    )
    rating = models.PositiveIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        help_text="Rating from 1 to 5",
    )
    review_text = models.TextField(blank=True)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "course_reviews"
        verbose_name = "Review"
        verbose_name_plural = "Reviews"
        ordering = ["-created_at"]
        unique_together = ["course", "student"]  # One review per student per course
        indexes = [
            models.Index(fields=["course", "-created_at"]),
            models.Index(fields=["student", "-created_at"]),
        ]

    def __str__(self):
        return f"{self.course.title} - {self.student.email} - {self.rating} stars"

    def save(self, *args, **kwargs):
        """Update course average rating when review is saved."""
        super().save(*args, **kwargs)
        self.update_course_rating()

    def delete(self, *args, **kwargs):  # type: ignore
        """Update course average rating when review is deleted."""
        super().delete(*args, **kwargs)
        self.update_course_rating()

    def update_course_rating(self):
        """Recalculate course average rating."""
        from django.db.models import Avg, Count

        stats = Review.objects.filter(course=self.course).aggregate(
            avg_rating=Avg("rating"), total_reviews=Count("id")
        )
        self.course.average_rating = stats["avg_rating"] or 0
        self.course.total_reviews = stats["total_reviews"] or 0
        self.course.save(update_fields=["average_rating", "total_reviews"])


class Quiz(models.Model):
    """MCQ Quiz model."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="quizzes")
    title = models.CharField(max_length=200)
    pin_code = models.CharField(max_length=10)
    duration_minutes = models.PositiveIntegerField(help_text="Duration in minutes")
    expires_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="If set, the quiz link becomes inaccessible after this datetime.",
    )
    show_question_breakdown = models.BooleanField(
        default=True,
        help_text="Whether students can view question-by-question results after submission.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "quizzes"
        verbose_name = "Quiz"
        verbose_name_plural = "Quizzes"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.course.title} - {self.title}"

    def is_expired(self):
        """Return True if the quiz link has expired."""
        if self.expires_at is None:
            return False
        return timezone.now() > self.expires_at


class QuizQuestion(models.Model):
    """MCQ or True/False Quiz Question model."""

    class QuestionType(models.TextChoices):
        MCQ = "MCQ", "Multiple Choice (4 Options)"
        TRUE_FALSE = "TRUE_FALSE", "True / False (2 Options)"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="questions")
    question_type = models.CharField(
        max_length=20, choices=QuestionType.choices, default=QuestionType.MCQ
    )
    question_text = models.TextField()
    option_a = models.CharField(max_length=255)
    option_b = models.CharField(max_length=255)
    option_c = models.CharField(max_length=255, blank=True, default="")
    option_d = models.CharField(max_length=255, blank=True, default="")

    class CorrectOption(models.TextChoices):
        A = "A", "Option A"
        B = "B", "Option B"
        C = "C", "Option C"
        D = "D", "Option D"

    correct_option = models.CharField(max_length=1, choices=CorrectOption.choices)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "quiz_questions"
        verbose_name = "Quiz Question"
        verbose_name_plural = "Quiz Questions"
        ordering = ["created_at"]

    def __str__(self):
        return f"Quiz: {self.quiz.title} - Question: {self.question_text[:50]}"


class QuizSubmission(models.Model):
    """Student submission/attempt for a Quiz."""

    class DisqualificationReason(models.TextChoices):
        EXCESSIVE_WARNINGS = "excessive_warnings", "Excessive Warnings"
        MANUAL = "manual", "Manual Override"
        TIME_EXPIRED = "time_expired", "Time Expired"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name="submissions")
    student = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="quiz_submissions"
    )
    score = models.IntegerField(default=0)
    total_questions = models.IntegerField(default=0)
    warnings_count = models.IntegerField(default=0)
    started_at = models.DateTimeField(default=timezone.now)
    completed_at = models.DateTimeField(null=True, blank=True)

    shuffled_question_ids = models.JSONField(default=list, blank=True)
    # Stores submitted answers: [{"question_id": "...", "selected_option": "A/B/C/D"}, ...]
    student_answers = models.JSONField(default=list, blank=True)
    is_disqualified = models.BooleanField(default=False)
    disqualification_reason = models.CharField(
        max_length=50, blank=True, choices=DisqualificationReason.choices
    )
    disqualified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "quiz_submissions"
        verbose_name = "Quiz Submission"
        verbose_name_plural = "Quiz Submissions"
        unique_together = ["student", "quiz"]
        ordering = ["-completed_at"]
        indexes = [
            models.Index(fields=["is_disqualified"]),
            models.Index(fields=["warnings_count"]),
        ]

    def __str__(self):
        return f"{self.student.email} - Quiz: {self.quiz.title} - Score: {self.score}/{self.total_questions}"


class CourseMaterial(models.Model):
    """Course materials uploaded by instructors."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    course = models.ForeignKey(
        Course, on_delete=models.CASCADE, related_name="materials"
    )
    title = models.CharField(max_length=255)
    file = models.FileField(upload_to="courses/materials/")
    file_size = models.PositiveIntegerField(help_text="File size in bytes")
    file_type = models.CharField(
        max_length=50, blank=True, help_text="e.g. PDF, IMAGE, WORD, EXCEL, etc."
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)
    uploaded_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, related_name="uploaded_materials"
    )

    class Meta:
        db_table = "course_materials"
        verbose_name = "Course Material"
        verbose_name_plural = "Course Materials"
        ordering = ["-uploaded_at"]

    def __str__(self):
        return f"{self.course.title} - {self.title}"
