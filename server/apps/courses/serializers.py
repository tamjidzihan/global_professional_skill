"""
Serializers for courses app.
"""

from rest_framework import serializers
from django.utils.text import slugify
from django.utils import timezone
from django.db.models import Q
from django.db import transaction
from .models import (
    Category,
    Course,
    Section,
    Lesson,
    Review,
    CourseStatus,
    Quiz,
    QuizQuestion,
    QuizSubmission,
    CourseMaterial,
    CourseAnnouncement,
    LessonType,
)
from .validators import validate_audio_file

# pyrefly: ignore [missing-import]
from apps.accounts.serializers import UserSerializer


class CategorySerializer(serializers.ModelSerializer):
    """Serializer for Category model."""

    course_count = serializers.SerializerMethodField()
    slug = serializers.SlugField(required=False, allow_blank=True)

    class Meta:
        model = Category
        fields = (
            "id",
            "name",
            "slug",
            "description",
            "icon",
            "is_active",
            "course_count",
            "created_at",
        )
        read_only_fields = ("id", "created_at")

    def get_course_count(self, obj):
        return obj.courses.filter(status=CourseStatus.PUBLISHED).count()

    def validate(self, attrs):
        """Auto-generate slug from name if not provided."""
        if "name" in attrs:
            attrs["slug"] = slugify(attrs["name"])

            # Check for slug uniqueness
            slug = attrs["slug"]
            if self.instance:
                if (
                    Category.objects.filter(slug=slug)
                    .exclude(id=self.instance.id)
                    .exists()
                ):
                    raise serializers.ValidationError(
                        {"name": "Category with this name already exists."}
                    )
            else:
                if Category.objects.filter(slug=slug).exists():
                    raise serializers.ValidationError(
                        {"name": "Category with this name already exists."}
                    )
        return attrs

    def create(self, validated_data):
        """Create category with validated data (slug is already set in validate)."""
        return super().create(validated_data)


class LessonSerializer(serializers.ModelSerializer):
    """Serializer for Lesson model."""

    audio_file = serializers.FileField(
        required=False,
        allow_empty_file=False,
        write_only=True,
        validators=[validate_audio_file],
    )
    has_audio = serializers.BooleanField(source="audio_file", read_only=True)

    class Meta:
        model = Lesson
        fields = (
            "id",
            "section",
            "title",
            "lesson_type",
            "content",
            "video_url",
            "video_duration",
            "audio_file",
            "has_audio",
            "resources",
            "is_preview",
            "is_completed",
            "order",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate(self, attrs):
        lesson_type = attrs.get(
            "lesson_type",
            self.instance.lesson_type if self.instance else LessonType.VIDEO,
        )
        audio_file = attrs.get(
            "audio_file", self.instance.audio_file if self.instance else None
        )
        if lesson_type == LessonType.AUDIO and not audio_file:
            raise serializers.ValidationError(
                {"audio_file": "An audio file is required for Audio lessons."}
            )
        if lesson_type != LessonType.AUDIO and attrs.get("audio_file"):
            raise serializers.ValidationError(
                {"audio_file": "Audio files can only be added to Audio lessons."}
            )
        return attrs

    def update(self, instance, validated_data):
        previous_audio = instance.audio_file
        previous_name = previous_audio.name if previous_audio else None
        previous_storage = previous_audio.storage if previous_audio else None
        next_type = validated_data.get("lesson_type", instance.lesson_type)
        replacing_audio = "audio_file" in validated_data
        if instance.audio_file and next_type != LessonType.AUDIO:
            validated_data["audio_file"] = None

        updated = super().update(instance, validated_data)
        if (
            previous_name
            and previous_storage
            and (next_type != LessonType.AUDIO or replacing_audio)
            and updated.audio_file.name != previous_name
        ):
            transaction.on_commit(
                lambda: previous_storage.delete(previous_name)
            )
        return updated


class LessonListSerializer(serializers.ModelSerializer):
    """Simplified serializer for lesson list."""

    has_audio = serializers.BooleanField(source="audio_file", read_only=True)

    class Meta:
        model = Lesson
        fields = (
            "id",
            "title",
            "lesson_type",
            "video_duration",
            "has_audio",
            "is_preview",
            "is_completed",
            "order",
        )


class SectionSerializer(serializers.ModelSerializer):
    """Serializer for Section model with lessons."""

    lessons = LessonListSerializer(many=True, read_only=True)
    lesson_count = serializers.SerializerMethodField()

    class Meta:
        model = Section
        fields = (
            "id",
            "course",
            "title",
            "description",
            "order",
            "lessons",
            "lesson_count",
            "created_at",
        )
        read_only_fields = ("id", "created_at")

    def get_lesson_count(self, obj):
        return obj.lessons.count()


class SectionCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating sections."""

    class Meta:
        model = Section
        fields = ("id", "course", "title", "description", "order")
        read_only_fields = ("id",)


class ReviewSerializer(serializers.ModelSerializer):
    """Serializer for Review model."""

    student_name = serializers.CharField(source="student.get_full_name", read_only=True)
    student_email = serializers.EmailField(source="student.email", read_only=True)

    class Meta:
        model = Review
        fields = (
            "id",
            "course",
            "student",
            "student_name",
            "student_email",
            "rating",
            "review_text",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "student", "created_at", "updated_at")

    def validate(self, attrs):
        """Validate review."""
        request = self.context.get("request")
        course = attrs.get("course")

        # Check if user is enrolled in the course
        from apps.enrollments.models import Enrollment

        if not Enrollment.objects.filter(student=request.user, course=course).exists():  # type: ignore
            raise serializers.ValidationError(
                "You must be enrolled in this course to leave a review."
            )

        # Check if user already reviewed
        if self.instance is None:  # Creating new review
            if Review.objects.filter(student=request.user, course=course).exists():  # type: ignore
                raise serializers.ValidationError(
                    "You have already reviewed this course. You can update your existing review."
                )

        return attrs

    def create(self, validated_data):
        """Create review with current user as student."""
        validated_data["student"] = self.context["request"].user
        return super().create(validated_data)


class CourseListSerializer(serializers.ModelSerializer):
    """Simplified serializer for course list."""

    instructor_name = serializers.CharField(
        source="instructor.get_full_name", read_only=True
    )
    category_name = serializers.CharField(source="category.name", read_only=True)
    total_sections = serializers.SerializerMethodField()
    is_admission_open = serializers.SerializerMethodField()
    is_full = serializers.SerializerMethodField()
    coordinator_count = serializers.SerializerMethodField()

    class Meta:
        model = Course
        fields = (
            "id",
            "title",
            "slug",
            "short_description",
            "instructor_name",
            "coordinator_count",
            "category_name",
            "difficulty_level",
            "delivery_mode",
            "price",
            "is_free",
            "thumbnail",
            "who_can_join",
            "duration_hours",
            "total_classes",
            "status",
            "enrollment_count",
            "average_rating",
            "total_reviews",
            "total_sections",
            "available_seats",
            "total_seats",
            "is_admission_open",
            "is_full",
            "is_featured",
            "featured_order",
            "class_starts",
            "admission_deadline",
            "schedule",
            "venue",
            "created_at",
            "published_at",
        )
        read_only_fields = ("is_featured", "featured_order")

    def get_coordinator_count(self, obj):
        annotated_count = getattr(obj, "annotated_coordinator_count", None)
        return annotated_count if annotated_count is not None else obj.coordinators.count()

    def get_total_sections(self, obj):
        annotated_count = getattr(obj, "annotated_total_sections", None)
        return annotated_count if annotated_count is not None else obj.total_sections

    def get_is_admission_open(self, obj):
        return obj.is_admission_open

    def get_is_full(self, obj):
        return obj.is_full


class CourseMaterialSerializer(serializers.ModelSerializer):
    uploaded_by_name = serializers.CharField(
        source="uploaded_by.get_full_name", read_only=True
    )
    file_size_formatted = serializers.SerializerMethodField()

    class Meta:
        model = CourseMaterial
        fields = (
            "id",
            "course",
            "title",
            "file",
            "file_size",
            "file_size_formatted",
            "file_type",
            "uploaded_at",
            "uploaded_by",
            "uploaded_by_name",
        )
        read_only_fields = (
            "id",
            "course",
            "file_size",
            "file_type",
            "uploaded_at",
            "uploaded_by",
        )

    def get_file_size_formatted(self, obj):
        size = obj.file_size
        if size < 1024:
            return f"{size} B"
        elif size < 1024 * 1024:
            return f"{size / 1024:.2f} KB"
        else:
            return f"{size / (1024 * 1024):.2f} MB"

    def validate_file(self, value):
        # Limit size to 10MB
        if value.size > 10 * 1024 * 1024:
            raise serializers.ValidationError("File size cannot exceed 10MB.")

        import os

        ext = os.path.splitext(value.name)[1].lower()
        valid_extensions = [
            ".pdf",
            ".jpg",
            ".jpeg",
            ".png",
            ".gif",
            ".svg",
            ".webp",
            ".doc",
            ".docx",
            ".odt",
            ".xls",
            ".xlsx",
            ".ods",
            ".ppt",
            ".pptx",
            ".txt",
            ".zip",
            ".rar",
        ]
        if ext not in valid_extensions:
            raise serializers.ValidationError(
                "Unsupported file format. Allowed formats: PDF, Word, Excel, PowerPoint, Text, Images, or Archives."
            )
        return value

    def to_representation(self, instance):
        rep = super().to_representation(instance)
        request = self.context.get("request")
        if request and request.user and request.user.is_authenticated:
            user = request.user
            # Check if user is course instructor, coordinator, admin, or enrolled student
            from apps.enrollments.models import Enrollment

            is_enrolled = Enrollment.objects.filter(
                student=user, course=instance.course
            ).exists()
            is_instructor = instance.course.instructor == user or instance.course.coordinators.filter(id=user.id).exists()
            is_admin = user.role == "ADMIN"
            if not (is_enrolled or is_instructor or is_admin):
                rep["file"] = None
        else:
            rep["file"] = None
        return rep


class CourseAnnouncementSerializer(serializers.ModelSerializer):
    """Serializer for course-specific announcements."""

    created_by_detail = UserSerializer(source="created_by", read_only=True)
    course_title = serializers.CharField(source="course.title", read_only=True)

    class Meta:
        model = CourseAnnouncement
        fields = (
            "id",
            "course",
            "course_title",
            "title",
            "content",
            "is_visible",
            "start_date",
            "end_date",
            "created_at",
            "updated_at",
            "created_by",
            "created_by_detail",
        )
        read_only_fields = ("id", "created_by", "course")


class CourseDetailSerializer(serializers.ModelSerializer):
    """Detailed serializer for course."""

    instructor = UserSerializer(read_only=True)
    coordinators = UserSerializer(many=True, read_only=True)
    category = CategorySerializer(read_only=True)
    sections = SectionSerializer(many=True, read_only=True)
    reviews = ReviewSerializer(many=True, read_only=True)
    materials = CourseMaterialSerializer(many=True, read_only=True)
    announcements = serializers.SerializerMethodField()
    is_enrolled = serializers.SerializerMethodField()
    total_sections = serializers.SerializerMethodField()
    is_admission_open = serializers.SerializerMethodField()
    is_full = serializers.SerializerMethodField()

    class Meta:
        model = Course
        fields = (
            "id",
            "title",
            "slug",
            "description",
            "short_description",
            "instructor",
            "coordinators",
            "category",
            "difficulty_level",
            "delivery_mode",
            "price",
            "is_free",
            "thumbnail",
            "preview_video",
            "is_featured",
            "featured_order",
            "duration_hours",
            "total_classes",
            "requirements",
            "learning_outcomes",
            "target_audience",
            "who_can_join",
            "status",
            "sections",
            "materials",
            "enrollment_count",
            "average_rating",
            "total_reviews",
            "reviews",
            "is_enrolled",
            "total_sections",
            "available_seats",
            "total_seats",
            "class_starts",
            "admission_deadline",
            "schedule",
            "venue",
            "announcements",
            "is_admission_open",
            "is_full",
            "created_at",
            "updated_at",
            "published_at",
        )
        read_only_fields = ("is_featured", "featured_order")

    def get_is_enrolled(self, obj):
        """Check if current user is enrolled."""
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            from apps.enrollments.models import Enrollment

            return Enrollment.objects.filter(student=request.user, course=obj).exists()
        return False

    def get_announcements(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return []

        from apps.enrollments.models import Enrollment

        now = timezone.now()

        is_coord = hasattr(obj, "coordinators") and obj.coordinators.filter(id=request.user.id).exists()
        if request.user.is_admin_user or obj.instructor == request.user or is_coord:
            announcements = obj.announcements.all()
        else:
            if not Enrollment.objects.filter(student=request.user, course=obj).exists():
                return []
            announcements = obj.announcements.filter(
                is_visible=True,
            ).filter(Q(end_date__isnull=True) | Q(end_date__gte=now))

        return CourseAnnouncementSerializer(
            announcements.order_by("-created_at"),
            many=True,
            context={"request": request},
        ).data

    def get_total_sections(self, obj):
        return obj.total_sections

    def get_is_admission_open(self, obj):
        return obj.is_admission_open

    def get_is_full(self, obj):
        return obj.is_full


class CourseCreateUpdateSerializer(serializers.ModelSerializer):
    """Serializer for creating and updating courses."""

    class Meta:
        model = Course
        fields = (
            "id",
            "title",
            "description",
            "short_description",
            "category",
            "difficulty_level",
            "delivery_mode",
            "price",
            "thumbnail",
            "preview_video",
            "duration_hours",
            "total_classes",
            "requirements",
            "learning_outcomes",
            "target_audience",
            "who_can_join",
            "class_starts",
            "admission_deadline",
            "schedule",
            "venue",
            "total_seats",
            "available_seats",
            "status",
        )
        read_only_fields = ("id",)

    def validate_title(self, value):
        """Validate and generate slug."""
        slug = slugify(value)
        if self.instance:
            if Course.objects.filter(slug=slug).exclude(id=self.instance.id).exists():
                raise serializers.ValidationError(
                    "Course with this title already exists."
                )
        else:
            if Course.objects.filter(slug=slug).exists():
                raise serializers.ValidationError(
                    "Course with this title already exists."
                )
        return value

    def validate_total_seats(self, value):
        """Validate total seats."""
        if value < 1:
            raise serializers.ValidationError("Total seats must be at least 1.")
        return value

    def validate_available_seats(self, value):
        """Validate available seats."""
        total_seats = self.initial_data.get("total_seats")  # type: ignore
        if total_seats is not None:
            try:
                total_seats = int(total_seats)
            except (ValueError, TypeError):
                total_seats = 30
        else:
            total_seats = 30

        if value > total_seats:
            raise serializers.ValidationError(
                "Available seats cannot exceed total seats."
            )
        return value

    def validate_admission_deadline(self, value):
        """Validate admission deadline."""
        if value and value < timezone.now().date():
            raise serializers.ValidationError(
                "Admission deadline cannot be in the past."
            )
        return value

    def validate_class_starts(self, value):
        """Validate class start date."""
        if value and value < timezone.now().date():
            raise serializers.ValidationError("Class start date cannot be in the past.")
        return value

    def validate_status(self, value):
        """Validate status transitions."""
        if self.instance:
            old_status = self.instance.status

            # Instructors can only set DRAFT or PENDING
            if not self.context["request"].user.is_admin_user:
                if value not in [CourseStatus.DRAFT, CourseStatus.PENDING]:
                    raise serializers.ValidationError(
                        "You can only set course status to DRAFT or PENDING."
                    )

                # Cannot change from PENDING back to DRAFT
                if old_status == CourseStatus.PENDING and value == CourseStatus.DRAFT:
                    raise serializers.ValidationError(
                        "Cannot change status from PENDING back to DRAFT."
                    )
        else:
            # New courses must be DRAFT
            if value != CourseStatus.DRAFT:
                value = CourseStatus.DRAFT

        return value

    def create(self, validated_data):
        """Create course with instructor and slug."""
        validated_data["instructor"] = self.context["request"].user
        validated_data["slug"] = slugify(validated_data["title"])
        validated_data["status"] = CourseStatus.DRAFT

        # If available_seats not provided, set it to total_seats
        if "available_seats" not in validated_data:
            validated_data["available_seats"] = validated_data.get("total_seats", 30)

        return super().create(validated_data)

    def update(self, instance, validated_data):
        """Update course and regenerate slug if title changed."""
        if "title" in validated_data and validated_data["title"] != instance.title:
            validated_data["slug"] = slugify(validated_data["title"])
        return super().update(instance, validated_data)


class FeaturedCourseStatusSerializer(serializers.Serializer):
    is_featured = serializers.BooleanField()


class FeaturedCourseOrderSerializer(serializers.Serializer):
    course_ids = serializers.ListField(
        child=serializers.UUIDField(), allow_empty=True
    )

    def validate_course_ids(self, value):
        if len(value) != len(set(value)):
            raise serializers.ValidationError("Course IDs must not contain duplicates.")
        return value


class CourseReviewSerializer(serializers.ModelSerializer):
    """Serializer for admin course review."""

    class Meta:
        model = Course
        fields = ("status", "review_notes")

    def validate_status(self, value):
        """Validate status for admin review."""
        if value not in [
            CourseStatus.APPROVED,
            CourseStatus.PUBLISHED,
            CourseStatus.REJECTED,
            CourseStatus.DRAFT,
        ]:
            raise serializers.ValidationError(
                "Status must be APPROVED, PUBLISHED, REJECTED, or DRAFT."
            )
        return value

    def update(self, instance, validated_data):
        """Update course status and review info."""
        from django.utils import timezone

        instance.status = validated_data["status"]
        instance.review_notes = validated_data.get("review_notes", "")
        instance.reviewed_by = self.context["request"].user
        instance.reviewed_at = timezone.now()

        # Set published_at if status is PUBLISHED
        if instance.status == CourseStatus.PUBLISHED and not instance.published_at:
            instance.published_at = timezone.now()

        instance.save()
        return instance


class QuizQuestionSerializer(serializers.ModelSerializer):
    """Full question serializer for instructors/admins."""

    class Meta:
        model = QuizQuestion
        fields = (
            "id",
            "quiz",
            "question_type",
            "question_text",
            "option_a",
            "option_b",
            "option_c",
            "option_d",
            "correct_option",
            "created_at",
        )
        read_only_fields = ("id", "quiz", "created_at")

    def validate(self, attrs):
        question_type = attrs.get(
            "question_type",
            getattr(self.instance, "question_type", QuizQuestion.QuestionType.MCQ),
        )
        option_a = attrs.get(
            "option_a", getattr(self.instance, "option_a", "")
        )
        option_b = attrs.get(
            "option_b", getattr(self.instance, "option_b", "")
        )
        option_c = attrs.get(
            "option_c", getattr(self.instance, "option_c", "")
        )
        option_d = attrs.get(
            "option_d", getattr(self.instance, "option_d", "")
        )
        correct_option = attrs.get(
            "correct_option", getattr(self.instance, "correct_option", "A")
        )

        if question_type == QuizQuestion.QuestionType.TRUE_FALSE:
            # For True/False, option_a and option_b can default to True / False if empty
            if not option_a:
                attrs["option_a"] = "True"
            if not option_b:
                attrs["option_b"] = "False"
            attrs["option_c"] = ""
            attrs["option_d"] = ""
            if correct_option not in ["A", "B"]:
                raise serializers.ValidationError(
                    {"correct_option": "For True/False questions, correct option must be A (True) or B (False)."}
                )
        else:
            # For MCQ, all 4 options must be present
            if not option_a or not option_b or not option_c or not option_d:
                raise serializers.ValidationError(
                    "All 4 options (A, B, C, D) are required for Multiple Choice questions."
                )

        return attrs


class QuizStudentQuestionSerializer(serializers.ModelSerializer):
    """Stripped question serializer for students (omits correct_option)."""

    class Meta:
        model = QuizQuestion
        fields = (
            "id",
            "question_type",
            "question_text",
            "option_a",
            "option_b",
            "option_c",
            "option_d",
        )
        read_only_fields = ("id",)


class QuizSerializer(serializers.ModelSerializer):
    """Serializer for Quiz metadata."""

    question_count = serializers.SerializerMethodField()
    is_expired = serializers.SerializerMethodField()

    class Meta:
        model = Quiz
        fields = (
            "id",
            "course",
            "title",
            "pin_code",
            "duration_minutes",
            "expires_at",
            "show_question_breakdown",
            "is_expired",
            "question_count",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "course", "created_at", "updated_at")

    def get_question_count(self, obj):
        return obj.questions.count()

    def get_is_expired(self, obj):
        return obj.is_expired()


class QuizSubmissionSerializer(serializers.ModelSerializer):
    """Serializer for quiz submissions/attempts."""

    student_name = serializers.CharField(source="student.get_full_name", read_only=True)
    student_email = serializers.EmailField(source="student.email", read_only=True)
    student_organization_name = serializers.CharField(source="student.organization_name", read_only=True)
    student_employee_id = serializers.CharField(source="student.employee_id", read_only=True)
    quiz_title = serializers.CharField(source="quiz.title", read_only=True)
    course_title = serializers.CharField(source="quiz.course.title", read_only=True)
    course = serializers.CharField(source="quiz.course.id", read_only=True)
    can_view_question_breakdown = serializers.SerializerMethodField()
    questions = serializers.SerializerMethodField()

    class Meta:
        model = QuizSubmission
        fields = (
            "id",
            "quiz",
            "quiz_title",
            "course",
            "course_title",
            "student",
            "student_name",
            "student_email",
            "student_organization_name",
            "student_employee_id",
            "score",
            "total_questions",
            "warnings_count",
            "started_at",
            "completed_at",
            "is_disqualified",
            "disqualification_reason",
            "disqualified_at",
            "can_view_question_breakdown",
            "shuffled_question_ids",
            "student_answers",
            "questions",
        )
        read_only_fields = (
            "id",
            "started_at",
            "completed_at",
            "student",
            "quiz",
            "is_disqualified",
            "disqualification_reason",
            "disqualified_at",
            "shuffled_question_ids",
            "student_answers",
            "questions",
        )

    def get_questions(self, obj):
        """Return quiz questions with details for PDF generation."""
        # Only include questions in detail view (when context has 'view' and action is 'retrieve')
        view = self.context.get('view')
        if view and hasattr(view, 'action') and view.action == 'retrieve':
            questions = obj.quiz.questions.all()
            return QuizQuestionSerializer(questions, many=True).data
        return None

    def get_can_view_question_breakdown(self, obj):
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if user and user.is_authenticated and (
            user.is_instructor or user.is_admin_user
        ):
            return True
        return obj.quiz.show_question_breakdown

    def to_representation(self, instance):
        representation = super().to_representation(instance)
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if (
            user
            and user.is_authenticated
            and not user.is_instructor
            and not user.is_admin_user
            and not instance.quiz.show_question_breakdown
        ):
            representation["questions"] = None
            representation["student_answers"] = []
            representation["shuffled_question_ids"] = []
        return representation
