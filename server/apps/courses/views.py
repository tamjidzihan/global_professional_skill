"""
Views for courses app.
"""

from rest_framework import serializers, viewsets, status, generics
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from django.http import FileResponse
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from uuid import UUID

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
)
from .serializers import (
    CategorySerializer,
    CourseListSerializer,
    CourseDetailSerializer,
    CourseCreateUpdateSerializer,
    SectionSerializer,
    SectionCreateSerializer,
    LessonSerializer,
    ReviewSerializer,
    CourseReviewSerializer,
    QuizSerializer,
    QuizQuestionSerializer,
    QuizStudentQuestionSerializer,
    QuizSubmissionSerializer,
    CourseMaterialSerializer,
    CourseAnnouncementSerializer,
    FeaturedCourseOrderSerializer,
    FeaturedCourseStatusSerializer,
)
from apps.accounts.permissions import IsInstructor, IsAdmin, IsInstructorOrAdmin
from .permissions import IsCourseInstructorOrAdmin, IsEnrolledOrInstructor
from .quiz_import_parser import parse_and_validate_quiz_file
import logging

logger = logging.getLogger(__name__)


class FeaturedCourseOrderingFilter(OrderingFilter):
    """Keep featured courses first while preserving the requested regular ordering."""

    def filter_queryset(self, request, queryset, view):
        ordering = self.get_ordering(request, queryset, view) or []
        return queryset.order_by("-is_featured", "featured_order", *ordering, "pk")


class CategoryViewSet(viewsets.ModelViewSet):
    """ViewSet for course categories."""

    serializer_class = CategorySerializer
    queryset = Category.objects.filter(is_active=True)
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ["name", "description"]
    ordering_fields = ["name", "created_at"]
    ordering = ["name"]

    def get_permissions(self):
        """Admin-only for create, update, delete."""
        if self.action in ["create", "update", "partial_update", "destroy"]:
            return [IsAdmin()]
        return [AllowAny()]


class CourseViewSet(viewsets.ModelViewSet):
    """ViewSet for courses with approval workflow."""

    filter_backends = [DjangoFilterBackend, SearchFilter, FeaturedCourseOrderingFilter]
    filterset_fields = [
        "category",
        "difficulty_level",
        "delivery_mode",
        "is_free",
        "status",
    ]
    search_fields = [
        "title",
        "description",
        "instructor__first_name",
        "instructor__last_name",
        "venue",
        "schedule",
    ]
    ordering_fields = [
        "created_at",
        "published_at",
        "enrollment_count",
        "average_rating",
        "price",
        "class_starts",
        "admission_deadline",
    ]
    ordering = ["-created_at"]

    def get_serializer_class(self):  # type: ignore
        """Return appropriate serializer."""
        if self.action == "list":
            return CourseListSerializer
        elif self.action in ["create", "update", "partial_update"]:
            return CourseCreateUpdateSerializer
        elif self.action in ["review", "publish", "unpublish"]:
            return CourseReviewSerializer
        return CourseDetailSerializer

    def get_queryset(self):  # type: ignore
        """
        Filter queryset based on user role:
        - Public users: Only published courses
        - Students: Only published courses
        - Instructors: Their own courses + published courses
        - Admins: All courses
        """
        user = self.request.user

        if not user.is_authenticated or user.is_student:  # type: ignore
            queryset = (
                Course.objects.filter(status=CourseStatus.PUBLISHED)
                .select_related("instructor", "category")
                .prefetch_related("sections__lessons")
            )
        elif user.is_instructor:  # type: ignore
            # Allow instructors to see their own courses AND all published courses
            queryset = (
                Course.objects.filter(
                    Q(instructor=user) | Q(status=CourseStatus.PUBLISHED)
                )
                .select_related("instructor", "category")
                .prefetch_related("sections__lessons")
                .distinct()
            )
        elif user.is_admin_user:  # type: ignore
            queryset = Course.objects.select_related(
                "instructor", "category", "reviewed_by"
            ).prefetch_related("sections__lessons")
        else:
            queryset = (
                Course.objects.filter(status=CourseStatus.PUBLISHED)
                .select_related("instructor", "category")
                .prefetch_related("sections__lessons")
            )

        if self.action == "list":
            queryset = queryset.annotate(
                annotated_total_sections=Count("sections", distinct=True),
                annotated_coordinator_count=Count("coordinators", distinct=True),
            )
        return queryset

    def get_object(self):
        """Resolve course detail routes by slug while retaining UUID compatibility."""
        lookup_value = self.kwargs.get(self.lookup_url_kwarg or self.lookup_field)
        queryset = self.filter_queryset(self.get_queryset())

        try:
            UUID(str(lookup_value))
        except (ValueError, TypeError, AttributeError):
            instance = get_object_or_404(queryset, slug=lookup_value)
        else:
            instance = get_object_or_404(queryset, pk=lookup_value)

        self.check_object_permissions(self.request, instance)
        return instance

    def get_permissions(self):
        """Set permissions based on action."""
        if self.action == "create":
            return [IsInstructor()]
        elif self.action in ["update", "partial_update", "destroy"]:
            return [IsCourseInstructorOrAdmin()]
        elif self.action in [
            "review",
            "publish",
            "unpublish",
            "featured",
            "featured_status",
        ]:
            return [IsAdmin()]
        elif self.action in ["retrieve", "list"]:
            return [AllowAny()]
        return [IsAuthenticated()]

    def paginate_queryset(self, queryset):
        if (
            self.request.query_params.get("all") == "true"
            or self.request.query_params.get("no_page") == "true"
            or self.request.query_params.get("page_size") == "all"
        ):
            return None
        return super().paginate_queryset(queryset)

    def list(self, request, *args, **kwargs):
        """List courses."""
        queryset = self.filter_queryset(self.get_queryset())
        page = self.paginate_queryset(queryset)

        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(
                {"success": True, "data": serializer.data}
            )

        serializer = self.get_serializer(queryset, many=True)
        return Response({"success": True, "data": serializer.data})

    @action(detail=False, methods=["get", "put"], permission_classes=[IsAdmin])
    def featured(self, request):
        """List or reorder featured courses for administrators."""
        if request.method == "GET":
            queryset = (
                Course.objects.filter(is_featured=True)
                .select_related("instructor", "category")
                .prefetch_related("sections__lessons")
                .annotate(
                    annotated_total_sections=Count("sections", distinct=True),
                    annotated_coordinator_count=Count("coordinators", distinct=True),
                )
                .order_by("featured_order", "pk")
            )
            data = CourseListSerializer(
                queryset, many=True, context=self.get_serializer_context()
            ).data
            return Response({"success": True, "data": data})

        serializer = FeaturedCourseOrderSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        course_ids = serializer.validated_data["course_ids"]

        with transaction.atomic():
            locked_courses = list(Course.objects.select_for_update().order_by("pk"))
            featured_by_id = {
                course.id: course for course in locked_courses if course.is_featured
            }
            if set(course_ids) != set(featured_by_id):
                raise serializers.ValidationError(
                    {
                        "course_ids": (
                            "Include each currently featured course exactly once."
                        )
                    }
                )

            ordered_courses = [featured_by_id[course_id] for course_id in course_ids]
            for order, course in enumerate(ordered_courses):
                course.featured_order = order
            if ordered_courses:
                Course.objects.bulk_update(ordered_courses, ["featured_order"])

        queryset = (
            Course.objects.filter(is_featured=True)
            .select_related("instructor", "category")
            .prefetch_related("sections__lessons")
            .annotate(
                annotated_total_sections=Count("sections", distinct=True),
                annotated_coordinator_count=Count("coordinators", distinct=True),
            )
            .order_by("featured_order", "pk")
        )
        data = CourseListSerializer(
            queryset, many=True, context=self.get_serializer_context()
        ).data
        return Response({"success": True, "data": data})

    @action(
        detail=True,
        methods=["post"],
        permission_classes=[IsAdmin],
        url_path="featured-status",
    )
    def featured_status(self, request, pk=None):
        """Enable or disable a course's featured status for administrators."""
        serializer = FeaturedCourseStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        should_feature = serializer.validated_data["is_featured"]

        with transaction.atomic():
            course = self.get_object()
            locked_courses = list(Course.objects.select_for_update().order_by("pk"))
            locked_by_id = {locked_course.id: locked_course for locked_course in locked_courses}
            course = locked_by_id[course.id]
            featured_courses = sorted(
                (item for item in locked_courses if item.is_featured),
                key=lambda item: (
                    item.featured_order is None,
                    item.featured_order if item.featured_order is not None else 0,
                    str(item.id),
                ),
            )

            if should_feature and not course.is_featured:
                if course.status != CourseStatus.PUBLISHED:
                    raise serializers.ValidationError(
                        {"is_featured": "Only published courses can be featured."}
                    )
                course.is_featured = True
                course.featured_order = len(featured_courses)
                featured_courses.append(course)
            elif not should_feature and course.is_featured:
                course.is_featured = False
                course.featured_order = None
                featured_courses = [
                    item for item in featured_courses if item.id != course.id
                ]

            for order, featured_course in enumerate(featured_courses):
                featured_course.featured_order = order
            changed_courses = list(
                {item.id: item for item in [course, *featured_courses]}.values()
            )
            Course.objects.bulk_update(
                changed_courses, ["is_featured", "featured_order"]
            )

        course.refresh_from_db()
        data = CourseListSerializer(
            course, context=self.get_serializer_context()
        ).data
        return Response({"success": True, "data": data})

    def retrieve(self, request, *args, **kwargs):
        """Retrieve course details."""
        instance = self.get_object()
        serializer = self.get_serializer(instance)

        return Response({"success": True, "data": serializer.data})

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        """Create new course."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        course = serializer.save()

        return Response(
            {
                "success": True,
                "message": "Course created successfully.",
                "data": CourseDetailSerializer(
                    course, context={"request": request}
                ).data,
            },
            status=status.HTTP_201_CREATED,
        )

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        """Update course."""
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        course = serializer.save()

        return Response(
            {
                "success": True,
                "message": "Course updated successfully.",
                "data": CourseDetailSerializer(
                    course, context={"request": request}
                ).data,
            }
        )

    @action(detail=True, methods=["post"], permission_classes=[IsAdmin])
    @transaction.atomic
    def review(self, request, pk=None):
        """Admin review course (approve/reject/publish/unpublish)."""
        course = self.get_object()

        serializer = self.get_serializer(course, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()

        status_label = serializer.validated_data.get("status", course.status).lower()
        return Response(
            {
                "success": True,
                "message": f"Course {status_label} successfully.",
                "data": CourseDetailSerializer(
                    course, context={"request": request}
                ).data,
            }
        )

    @action(detail=True, methods=["post"], permission_classes=[IsAdmin])
    @transaction.atomic
    def publish(self, request, pk=None):
        """Admin directly publish a course at any time."""
        course = self.get_object()
        course.status = CourseStatus.PUBLISHED
        if not course.published_at:
            course.published_at = timezone.now()
        course.reviewed_by = request.user
        course.reviewed_at = timezone.now()
        course.save(update_fields=["status", "published_at", "reviewed_by", "reviewed_at"])
        return Response(
            {
                "success": True,
                "message": "Course published successfully.",
                "data": CourseDetailSerializer(course, context={"request": request}).data,
            }
        )

    @action(detail=True, methods=["post"], permission_classes=[IsAdmin])
    @transaction.atomic
    def unpublish(self, request, pk=None):
        """Admin directly unpublish a course at any time (reverts to DRAFT)."""
        course = self.get_object()
        course.status = CourseStatus.DRAFT
        course.reviewed_by = request.user
        course.reviewed_at = timezone.now()
        course.save(update_fields=["status", "reviewed_by", "reviewed_at"])
        return Response(
            {
                "success": True,
                "message": "Course unpublished successfully.",
                "data": CourseDetailSerializer(course, context={"request": request}).data,
            }
        )

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def submit_for_review(self, request, pk=None):
        """Submit course for admin review."""
        course = self.get_object()

        # Lead instructor, coordinator, or admin can submit
        is_coord = course.coordinators.filter(id=request.user.id).exists()
        if course.instructor != request.user and not is_coord and not request.user.is_admin_user:
            return Response(
                {
                    "success": False,
                    "error": {
                        "message": "Only the course instructor or coordinator can submit for review."
                    },
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        if course.status != CourseStatus.DRAFT:
            return Response(
                {
                    "success": False,
                    "error": {
                        "message": "Only DRAFT courses can be submitted for review."
                    },
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Validate course has content
        if not course.sections.exists():
            return Response(
                {
                    "success": False,
                    "error": {
                        "message": "Course must have at least one section before submission."
                    },
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        course.status = CourseStatus.PENDING
        course.save(update_fields=["status"])

        return Response(
            {"success": True, "message": "Course submitted for review successfully."}
        )

    @action(detail=True, methods=["get", "post"], permission_classes=[IsAuthenticated])
    def coordinators(self, request, pk=None):
        """
        GET: List coordinators for this course.
        POST: Add a coordinator to this course.
        """
        course = self.get_object()

        if request.method == "GET":
            coordinators = course.coordinators.all()
            from apps.accounts.serializers import UserSerializer

            serializer = UserSerializer(
                coordinators, many=True, context=self.get_serializer_context()
            )
            return Response({"success": True, "data": serializer.data})

        # POST: Add coordinator
        # Permission check: Caller must be admin or lead course instructor
        if not (request.user.is_admin_user or course.instructor == request.user):
            return Response(
                {
                    "success": False,
                    "error": {
                        "message": "Only the main course instructor or an admin can add coordinators."
                    },
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        instructor_id = request.data.get("instructor_id") or request.data.get("user_id")
        if not instructor_id:
            return Response(
                {
                    "success": False,
                    "error": {"message": "Instructor ID is required."},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        from apps.accounts.models import User, UserRole

        try:
            target_user = User.objects.get(id=instructor_id)
        except (User.DoesNotExist, ValueError):
            return Response(
                {
                    "success": False,
                    "error": {"message": "Selected user does not exist."},
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        # Requirement: Only an instructor can be a course coordinator
        if target_user.role != UserRole.INSTRUCTOR:
            return Response(
                {
                    "success": False,
                    "error": {
                        "message": "Only verified instructors can be added as course coordinators."
                    },
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not target_user.is_active:
            return Response(
                {
                    "success": False,
                    "error": {
                        "message": "Cannot add an inactive instructor as coordinator."
                    },
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if target_user.id == course.instructor_id:
            return Response(
                {
                    "success": False,
                    "error": {
                        "message": "The lead instructor of the course cannot be added as a coordinator."
                    },
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if course.coordinators.filter(id=target_user.id).exists():
            return Response(
                {
                    "success": False,
                    "error": {
                        "message": "This instructor is already assigned as a coordinator for this course."
                    },
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        course.coordinators.add(target_user)

        from apps.accounts.serializers import UserSerializer

        return Response(
            {
                "success": True,
                "message": f"{target_user.get_full_name()} added as coordinator successfully.",
                "data": UserSerializer(
                    target_user, context=self.get_serializer_context()
                ).data,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(
        detail=True,
        methods=["post", "delete"],
        url_path="coordinators/(?P<instructor_id>[^/.]+)",
        permission_classes=[IsAuthenticated],
    )
    def remove_coordinator_by_param(self, request, pk=None, instructor_id=None):
        """Remove a coordinator from this course via URL parameter."""
        return self._do_remove_coordinator(request, instructor_id)

    @action(
        detail=True,
        methods=["post", "delete"],
        url_path="remove-coordinator",
        permission_classes=[IsAuthenticated],
    )
    def remove_coordinator(self, request, pk=None):
        """Remove a coordinator from this course via request body."""
        instructor_id = (
            request.data.get("instructor_id")
            or request.data.get("user_id")
            or request.query_params.get("instructor_id")
        )
        return self._do_remove_coordinator(request, instructor_id)

    def _do_remove_coordinator(self, request, instructor_id):
        course = self.get_object()

        if not (request.user.is_admin_user or course.instructor == request.user):
            return Response(
                {
                    "success": False,
                    "error": {
                        "message": "Only the main course instructor or an admin can remove coordinators."
                    },
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        if not instructor_id:
            return Response(
                {
                    "success": False,
                    "error": {"message": "Instructor ID is required."},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        from apps.accounts.models import User

        try:
            target_user = User.objects.get(id=instructor_id)
        except (User.DoesNotExist, ValueError):
            return Response(
                {
                    "success": False,
                    "error": {"message": "Selected instructor does not exist."},
                },
                status=status.HTTP_404_NOT_FOUND,
            )

        if not course.coordinators.filter(id=target_user.id).exists():
            return Response(
                {
                    "success": False,
                    "error": {
                        "message": "This instructor is not a coordinator for this course."
                    },
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        course.coordinators.remove(target_user)

        return Response(
            {
                "success": True,
                "message": f"{target_user.get_full_name()} removed from coordinators.",
            }
        )

    @action(
        detail=True,
        methods=["get"],
        url_path="available-instructors",
        permission_classes=[IsAuthenticated],
    )
    def available_instructors(self, request, pk=None):
        """
        List or search available instructors that can be assigned as coordinators.
        Excludes the lead instructor and already assigned coordinators.
        Supports search by name (first_name, last_name) or email.
        """
        course = self.get_object()

        if not (request.user.is_admin_user or course.instructor == request.user):
            return Response(
                {
                    "success": False,
                    "error": {
                        "message": "Only the main course instructor or an admin can view available instructors."
                    },
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        from apps.accounts.models import User, UserRole
        from apps.accounts.serializers import UserSerializer

        query = request.query_params.get("search", "").strip()

        # Exclude primary instructor and existing coordinators
        assigned_coordinator_ids = list(
            course.coordinators.values_list("id", flat=True)
        )
        exclude_ids = assigned_coordinator_ids + [course.instructor_id]

        instructors_qs = User.objects.filter(
            role=UserRole.INSTRUCTOR, is_active=True
        ).exclude(id__in=exclude_ids)

        if query:
            instructors_qs = instructors_qs.filter(
                Q(first_name__icontains=query)
                | Q(last_name__icontains=query)
                | Q(email__icontains=query)
            )

        instructors = instructors_qs.order_by("first_name", "last_name")[:50]
        serializer = UserSerializer(
            instructors, many=True, context=self.get_serializer_context()
        )
        return Response({"success": True, "data": serializer.data})


class MyCoursesViewSet(viewsets.ModelViewSet):
    """
    ViewSet for instructors to manage their own courses.
    Provides list, retrieve, update, and delete functionalities for courses
    owned by the currently authenticated instructor.
    """

    permission_classes = [IsInstructor]
    pagination_class = None
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = [
        "category",
        "difficulty_level",
        "delivery_mode",
        "is_free",
        "status",
    ]
    search_fields = [
        "title",
        "description",
    ]
    ordering_fields = [
        "created_at",
        "published_at",
        "enrollment_count",
        "average_rating",
        "price",
        "status",
    ]
    ordering = ["-created_at"]

    def get_queryset(self):  # type: ignore
        """
        This view returns courses for the currently authenticated
        instructor (authored or coordinated).
        """
        return (
            Course.objects.filter(
                Q(instructor=self.request.user) | Q(coordinators=self.request.user)
            )
            .distinct()
            .select_related("instructor", "category", "reviewed_by")
            .prefetch_related("sections__lessons", "coordinators")
        )

    def get_serializer_class(self):  # type: ignore
        """Return appropriate serializer based on action."""
        if self.action == "list":
            return CourseListSerializer
        elif self.action in ["create", "update", "partial_update"]:
            return CourseCreateUpdateSerializer
        return CourseDetailSerializer

    def list(self, request, *args, **kwargs):
        """List instructor's courses."""
        queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)
        return Response({"success": True, "data": serializer.data})

    def retrieve(self, request, *args, **kwargs):
        """Retrieve course details."""
        instance = self.get_object()
        serializer = self.get_serializer(instance)

        return Response({"success": True, "data": serializer.data})

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        """Update course."""
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        course = serializer.save()

        return Response(
            {
                "success": True,
                "message": "Course updated successfully.",
                "data": CourseDetailSerializer(
                    course, context={"request": request}
                ).data,
            }
        )

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        """Delete course. Only main instructor or admin can delete."""
        instance = self.get_object()
        if not (request.user.is_admin_user or instance.instructor == request.user):
            return Response(
                {
                    "success": False,
                    "error": {
                        "message": "Only the main course instructor or an admin can delete this course."
                    },
                },
                status=status.HTTP_403_FORBIDDEN,
            )
        self.perform_destroy(instance)
        return Response(
            {"success": True, "message": "Course deleted successfully."},
            status=status.HTTP_204_NO_CONTENT,
        )


class SectionViewSet(viewsets.ModelViewSet):
    """ViewSet for course sections."""

    serializer_class = SectionSerializer
    permission_classes = [IsCourseInstructorOrAdmin]

    def get_queryset(self):  # type: ignore
        """Filter sections by course."""
        course_id = self.kwargs.get("course_pk")
        return Section.objects.filter(course_id=course_id).prefetch_related("lessons")

    def get_serializer_class(self):  # type: ignore
        """Use different serializer for creation."""
        if self.action in ["create", "update", "partial_update"]:
            return SectionCreateSerializer
        return SectionSerializer

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        """Create section."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        section = serializer.save()

        return Response(
            {
                "success": True,
                "message": "Section created successfully.",
                "data": SectionSerializer(section).data,
            },
            status=status.HTTP_201_CREATED,
        )


class LessonViewSet(viewsets.ModelViewSet):
    """ViewSet for lessons."""

    serializer_class = LessonSerializer

    def get_permissions(self):
        """Check enrollment for retrieve, or instructor/admin for CUD."""
        if self.action == "audio":
            return [IsAuthenticated()]
        if self.action == "retrieve":
            return [IsEnrolledOrInstructor()]
        return [IsCourseInstructorOrAdmin()]

    def get_queryset(self):  # type: ignore
        """Filter lessons by section."""
        section_id = self.kwargs.get("section_pk")
        return Lesson.objects.filter(section_id=section_id).select_related(
            "section__course"
        )

    @action(detail=True, methods=["get"], url_path="audio")
    def audio(self, request, *args, **kwargs):
        """Stream audio only to an enrolled student or authorized course staff."""
        lesson = self.get_object()
        if (
            str(lesson.section.course_id) != str(self.kwargs.get("course_pk"))
            or lesson.lesson_type != "AUDIO"
            or not lesson.audio_file
        ):
            return Response(status=status.HTTP_404_NOT_FOUND)

        from apps.enrollments.models import Enrollment

        course = lesson.section.course
        is_course_staff = (
            request.user.role == "ADMIN"
            or course.instructor_id == request.user.id
            or course.coordinators.filter(id=request.user.id).exists()
        )
        is_enrolled_student = (
            request.user.role == "STUDENT"
            and Enrollment.objects.filter(
                student=request.user, course=course
            ).exists()
        )
        if not (is_course_staff or is_enrolled_student):
            return Response(
                {"detail": "You are not authorized to listen to this lesson."},
                status=status.HTTP_403_FORBIDDEN,
            )

        try:
            audio_stream = lesson.audio_file.open("rb")
        except FileNotFoundError:
            logger.exception("Audio file is missing for lesson %s", lesson.id)
            return Response(
                {"detail": "The lesson audio is currently unavailable."},
                status=status.HTTP_404_NOT_FOUND,
            )

        import mimetypes

        content_type = mimetypes.guess_type(lesson.audio_file.name)[0]
        response = FileResponse(
            audio_stream,
            content_type=content_type or "application/octet-stream",
        )
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        """Create lesson."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        lesson = serializer.save()

        return Response(
            {
                "success": True,
                "message": "Lesson created successfully.",
                "data": serializer.data,
            },
            status=status.HTTP_201_CREATED,
        )

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        """Update lesson while preserving the API response shape used by clients."""
        partial = kwargs.pop("partial", False)
        lesson = self.get_object()
        serializer = self.get_serializer(
            lesson, data=request.data, partial=partial
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            {
                "success": True,
                "message": "Lesson updated successfully.",
                "data": serializer.data,
            }
        )

    @action(detail=True, methods=["post"], url_path="toggle-complete")
    @transaction.atomic
    def toggle_complete(self, request, *args, **kwargs):
        """Toggle lesson completion status and update student progress."""
        lesson = self.get_object()
        course = lesson.section.course

        # Explicit check: Only course instructor, coordinator, or admin can update progress
        is_coord = course.coordinators.filter(id=request.user.id).exists()
        if course.instructor != request.user and not is_coord and not request.user.is_admin_user:
            return Response(
                {
                    "success": False,
                    "message": "Only the course instructor or coordinator can update class progress.",
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        lesson.is_completed = not lesson.is_completed
        lesson.save()  # Trigger potential signals or model logic

        # If it's an online or hybrid course, update student progress
        if course.delivery_mode in ["ONLINE", "BOTH"]:
            enrollments = course.enrollments.all()
            for enrollment in enrollments:
                enrollment.update_progress()
                enrollment.save()  # Ensure progress_percentage is saved

        return Response(
            {
                "success": True,
                "message": f"Class marked as {'completed' if lesson.is_completed else 'incomplete'}",
                "data": LessonSerializer(lesson).data,
            }
        )


class ReviewViewSet(viewsets.ModelViewSet):
    """ViewSet for course reviews."""

    serializer_class = ReviewSerializer
    filter_backends = [OrderingFilter]
    ordering_fields = ["created_at", "rating"]
    ordering = ["-created_at"]

    def get_permissions(self):
        """
        - Allow anyone to view reviews (list, retrieve)
        - Require authentication for creating, updating, deleting reviews
        """
        if self.action in ["list", "retrieve"]:
            return [AllowAny()]
        return [IsAuthenticated()]

    def get_queryset(self):  # type: ignore
        """Filter reviews by course."""
        course_id = self.kwargs.get("course_pk")
        return Review.objects.filter(course_id=course_id).select_related(
            "student", "course"
        )

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        """Create review."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        review = serializer.save()

        return Response(
            {
                "success": True,
                "message": "Review submitted successfully.",
                "data": serializer.data,
            },
            status=status.HTTP_201_CREATED,
        )

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        """Update review."""
        partial = kwargs.pop("partial", False)
        instance = self.get_object()

        # Only review owner can update
        if instance.student != request.user:
            return Response(
                {
                    "success": False,
                    "error": {"message": "You can only update your own reviews."},
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(
            {
                "success": True,
                "message": "Review updated successfully.",
                "data": serializer.data,
            }
        )

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        """Delete review."""
        instance = self.get_object()

        # Only review owner or admin can delete
        if instance.student != request.user and not request.user.is_admin_user:
            return Response(
                {
                    "success": False,
                    "error": {"message": "You can only delete your own reviews."},
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        self.perform_destroy(instance)
        return Response(
            {
                "success": True,
                "message": "Review deleted successfully.",
            },
            status=status.HTTP_204_NO_CONTENT,
        )


class CourseAnnouncementViewSet(viewsets.ModelViewSet):
    """ViewSet for course-specific announcements."""

    serializer_class = CourseAnnouncementSerializer
    pagination_class = None

    def get_permissions(self):
        if self.action in ["list", "retrieve"]:
            return [IsAuthenticated()]
        if self.action == "create":
            return [IsAuthenticated()]
        return [IsCourseInstructorOrAdmin()]

    def get_queryset(self):  # type: ignore
        course_id = self.kwargs.get("course_pk")
        user = self.request.user
        now = timezone.now()

        queryset = CourseAnnouncement.objects.select_related("course", "created_by")
        if course_id:
            queryset = queryset.filter(course_id=course_id)

        if user.is_admin_user:  # type: ignore
            return queryset

        if user.is_instructor:  # type: ignore
            return queryset.filter(
                Q(course__instructor=user) | Q(course__coordinators=user)
            ).distinct()

        # Student access: only enrolled students see visible and active announcements
        from apps.enrollments.models import Enrollment

        enrolled_course_ids = Enrollment.objects.filter(student=user).values_list(
            "course_id", flat=True
        )

        queryset = queryset.filter(
            course_id__in=enrolled_course_ids, is_visible=True
        ).filter(Q(end_date__isnull=True) | Q(end_date__gte=now))

        return queryset

    def create(self, request, *args, **kwargs):
        course_id = self.kwargs.get("course_pk") or request.data.get("course")
        if not course_id:
            return Response(
                {"success": False, "error": {"message": "Course ID is required."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            course = Course.objects.get(id=course_id)
        except Course.DoesNotExist:
            return Response(
                {"success": False, "error": {"message": "Course not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        is_coord = course.coordinators.filter(id=request.user.id).exists()
        if not request.user.is_admin_user and course.instructor != request.user and not is_coord:  # type: ignore
            return Response(
                {
                    "success": False,
                    "error": {
                        "message": "You do not have permission to manage announcements for this course."
                    },
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        announcement = serializer.save(course=course, created_by=request.user)

        # Notify enrolled students via email
        try:
            from apps.enrollments.models import Enrollment
            from apps.core.notification_service import dispatch_notification
            enrollments = Enrollment.objects.filter(course=course).select_related("student")
            instructor_name = request.user.get_full_name() or request.user.email
            for enrollment in enrollments:
                dispatch_notification(
                    "EMAIL_INSTRUCTOR_ANNOUNCEMENT",
                    user=enrollment.student,
                    context={
                        "instructor_name": instructor_name,
                        "course_name": course.title,
                        "announcement_content": announcement.content,
                    }
                )
        except Exception as e:
            logger.error(f"Error sending instructor announcement emails: {str(e)}")

        return Response(
            {
                "success": True,
                "message": "Course announcement created successfully.",
                "data": serializer.data,
            },
            status=status.HTTP_201_CREATED,
        )

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return Response({"success": True, "data": serializer.data})

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        serializer = self.get_serializer(queryset.order_by("-created_at"), many=True)
        return Response({"success": True, "data": serializer.data})

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            {
                "success": True,
                "message": "Course announcement updated successfully.",
                "data": serializer.data,
            }
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        self.perform_destroy(instance)
        return Response(
            {"success": True, "message": "Course announcement deleted successfully."},
            status=status.HTTP_204_NO_CONTENT,
        )


from rest_framework.views import APIView


class QuizLookupView(APIView):
    """View to lookup basic quiz details by quiz ID alone (for student redirection/init)."""

    permission_classes = [IsAuthenticated]

    def get(self, request, pk=None):
        try:
            quiz = Quiz.objects.get(pk=pk)
        except Quiz.DoesNotExist:
            return Response(
                {"success": False, "error": {"message": "Quiz not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Check expiration
        if quiz.is_expired():
            return Response(
                {
                    "success": False,
                    "expired": True,
                    "error": {
                        "message": "This quiz link has expired. The exam window is now closed."
                    },
                },
                status=status.HTTP_410_GONE,
            )

        # Verify enrollment for student
        user = request.user
        if not user.is_admin_user and not user.is_instructor:
            from apps.enrollments.models import Enrollment

            if not Enrollment.objects.filter(student=user, course=quiz.course).exists():
                return Response(
                    {
                        "success": False,
                        "error": {
                            "message": "You must be enrolled in this course to access the quiz."
                        },
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

        return Response(
            {
                "success": True,
                "data": {
                    "id": str(quiz.id),
                    "course": str(quiz.course.id),
                    "title": quiz.title,
                    "duration_minutes": quiz.duration_minutes,
                    "question_count": quiz.questions.count(),  # type: ignore
                    "expires_at": quiz.expires_at.isoformat() if quiz.expires_at else None,
                    "is_expired": quiz.is_expired(),
                },
            }
        )


class LogWarningView(APIView):
    """View to log anti-cheat warnings and handle auto-disqualification."""

    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request):
        submission_id = request.data.get("submission_id")
        if not submission_id:
            return Response(
                {"success": False, "error": {"message": "submission_id is required."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            submission = QuizSubmission.objects.get(pk=submission_id)
        except QuizSubmission.DoesNotExist:
            return Response(
                {"success": False, "error": {"message": "Quiz submission not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Check if student is authorized for this submission
        if (
            submission.student != request.user
            and not request.user.is_admin_user
            and not request.user.is_instructor
        ):
            return Response(
                {"success": False, "error": {"message": "Unauthorized."}},
                status=status.HTTP_403_FORBIDDEN,
            )

        if submission.completed_at is not None or submission.is_disqualified:
            return Response(
                {
                    "success": True,
                    "data": {
                        "status": (
                            "disqualified"
                            if submission.is_disqualified
                            else "completed"
                        ),
                        "warnings_count": submission.warnings_count,
                        "warnings_remaining": 0,
                        "message": "Submission is already closed or student is disqualified.",
                    },
                }
            )

        # Increment warning count
        submission.warnings_count += 1

        # Check threshold
        if submission.warnings_count >= 3:
            submission.is_disqualified = True
            submission.disqualification_reason = (
                QuizSubmission.DisqualificationReason.EXCESSIVE_WARNINGS
            )
            submission.disqualified_at = timezone.now()
            submission.score = 0
            submission.completed_at = timezone.now()
            submission.save()

            # Notify instructor
            from .notifications import send_disqualification_email

            send_disqualification_email(submission)

            return Response(
                {
                    "success": True,
                    "data": {
                        "status": "disqualified",
                        "warnings_count": submission.warnings_count,
                        "warnings_remaining": 0,
                        "message": "Disqualified due to excessive proctoring violations.",
                    },
                }
            )
        else:
            submission.save()
            return Response(
                {
                    "success": True,
                    "data": {
                        "status": "warning_logged",
                        "warnings_count": submission.warnings_count,
                        "warnings_remaining": 3 - submission.warnings_count,
                        "message": f"Warning logged. {3 - submission.warnings_count} warning(s) remaining.",
                    },
                }
            )


class UndisqualifyStudentView(APIView):
    """View for instructors/admins to un-disqualify a student's quiz submission."""

    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, pk=None):
        try:
            submission = QuizSubmission.objects.get(pk=pk)
        except QuizSubmission.DoesNotExist:
            return Response(
                {"success": False, "error": {"message": "Submission not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        # Check if the requesting user is the instructor/coordinator of this course or an admin
        user = request.user
        is_instructor = (
            submission.quiz.course.instructor == user
            or submission.quiz.course.coordinators.filter(id=user.id).exists()
        )
        is_admin = user.is_admin_user

        if not (is_instructor or is_admin):
            return Response(
                {
                    "success": False,
                    "error": {
                        "message": "Only the course instructor or an admin can un-disqualify a student."
                    },
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        # Reset proctoring/disqualification fields
        submission.is_disqualified = False
        submission.disqualification_reason = ""
        submission.disqualified_at = None
        submission.warnings_count = 0
        submission.completed_at = None
        submission.score = 0
        submission.save()

        return Response(
            {
                "success": True,
                "message": "Student has been successfully un-disqualified and warnings reset.",
                "data": QuizSubmissionSerializer(
                    submission, context=self.get_serializer_context()
                ).data,
            }
        )


class DeleteQuizSubmissionView(APIView):
    """Allow an instructor or admin to permanently delete a quiz submission."""

    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def delete(self, request, pk=None):
        try:
            submission = QuizSubmission.objects.select_related("quiz__course").get(
                pk=pk
            )
        except QuizSubmission.DoesNotExist:
            return Response(
                {"success": False, "error": {"message": "Submission not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        user = request.user
        is_instructor = (
            submission.quiz.course.instructor == user
            or submission.quiz.course.coordinators.filter(id=user.id).exists()
        )
        is_admin = user.is_admin_user

        if not (is_instructor or is_admin):
            return Response(
                {
                    "success": False,
                    "error": {
                        "message": "Only the course instructor or an admin can delete a quiz submission."
                    },
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        submission.delete()
        return Response(
            {"success": True, "message": "Quiz submission deleted successfully."},
            status=status.HTTP_200_OK,
        )


class QuizViewSet(viewsets.ModelViewSet):
    """ViewSet for Course Quizzes."""

    serializer_class = QuizSerializer
    pagination_class = None

    def get_permissions(self):
        if self.action in ["list", "retrieve", "start", "submit"]:
            return [IsAuthenticated()]
        return [IsCourseInstructorOrAdmin()]

    def get_queryset(self):  # type: ignore
        course_id = self.kwargs.get("course_pk")
        user = self.request.user
        if not user.is_authenticated:
            return Quiz.objects.none()

        if user.is_instructor or user.is_admin_user:  # type: ignore
            return Quiz.objects.filter(course_id=course_id)

        # For students: they can retrieve, start, or submit a specific quiz detail, but list is empty/hidden
        if self.action in ["retrieve", "start", "submit"]:
            return Quiz.objects.filter(course_id=course_id)
        return Quiz.objects.none()

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)
        return Response({"success": True, "data": serializer.data})

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return Response({"success": True, "data": serializer.data})

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(
            instance, data=request.data, partial=kwargs.get("partial", False)
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            {
                "success": True,
                "message": "Quiz updated successfully.",
                "data": serializer.data,
            }
        )

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        course_id = self.kwargs.get("course_pk")
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(course_id=course_id)
        return Response(
            {
                "success": True,
                "message": "Quiz created successfully.",
                "data": serializer.data,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated])
    @transaction.atomic
    def start(self, request, course_pk=None, pk=None):
        quiz = self.get_object()
        user = request.user
        pin_code = request.data.get("pin_code")

        # 0. Check expiration (students only — instructors/admins can always preview)
        is_preview = user.is_admin_user or user.is_instructor
        if not is_preview and quiz.is_expired():
            return Response(
                {
                    "success": False,
                    "expired": True,
                    "error": {
                        "message": "This quiz link has expired. The exam window is now closed."
                    },
                },
                status=status.HTTP_410_GONE,
            )

        # 1. Verify enrollment if student
        if not user.is_admin_user and not user.is_instructor:
            from apps.enrollments.models import Enrollment

            if not Enrollment.objects.filter(student=user, course=quiz.course).exists():
                return Response(
                    {
                        "success": False,
                        "error": {
                            "message": "You must be enrolled in this course to take the quiz."
                        },
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

        # 2. Verify PIN
        if quiz.pin_code != pin_code:
            return Response(
                {"success": False, "error": {"message": "Invalid PIN code."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # 3. Check for existing submission
        submission, created = QuizSubmission.objects.get_or_create(
            quiz=quiz, student=user, defaults={"started_at": timezone.now()}
        )

        if not created:
            if not is_preview:
                if submission.is_disqualified:
                    return Response(
                        {
                            "success": False,
                            "error": {
                                "message": "You have been disqualified from this quiz."
                            },
                            "data": QuizSubmissionSerializer(
                                submission, context=self.get_serializer_context()
                            ).data,
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                if submission.completed_at is not None:
                    return Response(
                        {
                            "success": False,
                            "error": {
                                "message": "You have already completed this quiz."
                            },
                            "data": QuizSubmissionSerializer(
                                submission, context=self.get_serializer_context()
                            ).data,
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                # Check time limit
                elapsed_time = timezone.now() - submission.started_at
                allowed_time = elapsed_time.total_seconds() / 60.0
                if allowed_time >= quiz.duration_minutes:
                    submission.completed_at = (
                        submission.started_at
                        + timezone.timedelta(minutes=quiz.duration_minutes)
                    )
                    submission.score = 0
                    submission.total_questions = quiz.questions.count()
                    submission.save()
                    return Response(
                        {
                            "success": False,
                            "error": {
                                "message": "Time has expired for this quiz attempt."
                            },
                            "data": QuizSubmissionSerializer(
                                submission, context=self.get_serializer_context()
                            ).data,
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
            else:
                if submission.completed_at is not None:
                    # Instructors can preview repeatedly
                    submission.completed_at = None
                    submission.started_at = timezone.now()
                    submission.save()

        # Shuffling logic
        questions = quiz.questions.all()
        q_ids = [str(q.id) for q in questions]

        if not is_preview:
            # Generate deterministic shuffle if not set
            if not submission.shuffled_question_ids:
                import random

                seed = f"{user.id}_{quiz.id}"
                r = random.Random(seed)
                shuffled_ids = q_ids.copy()
                r.shuffle(shuffled_ids)
                submission.shuffled_question_ids = shuffled_ids
                submission.save()

            # Map actual questions to shuffled sequence
            q_map = {str(q.id): q for q in questions}
            ordered_questions = []
            if submission.shuffled_question_ids:
                for q_id in submission.shuffled_question_ids:
                    if q_id in q_map:
                        ordered_questions.append(q_map[q_id])
                # Append any questions that might have been added to the database since quiz start
                for q in questions:
                    if str(q.id) not in submission.shuffled_question_ids:
                        ordered_questions.append(q)
            else:
                ordered_questions = list(questions)
        else:
            ordered_questions = list(questions)

        serializer = QuizStudentQuestionSerializer(ordered_questions, many=True)

        # Calculate remaining seconds
        elapsed_seconds = (timezone.now() - submission.started_at).total_seconds()
        remaining_seconds = max(0, int((quiz.duration_minutes * 60) - elapsed_seconds))

        return Response(
            {
                "success": True,
                "data": {
                    "quiz": QuizSerializer(quiz).data,
                    "questions": serializer.data,
                    "remaining_seconds": remaining_seconds,
                    "submission_id": submission.id,
                    "warnings_count": (
                        submission.warnings_count if not is_preview else 0
                    ),
                    "is_disqualified": (
                        submission.is_disqualified if not is_preview else False
                    ),
                    "answered_questions": (
                        [ans.get("question_id") for ans in submission.student_answers] if not is_preview else []
                    ),
                },
            }
        )

    @action(detail=True, methods=["get"], permission_classes=[IsCourseInstructorOrAdmin])
    def submissions(self, request, course_pk=None, pk=None):
        """List all submissions for a specific quiz (Instructor/Admin only)"""
        quiz = self.get_object()
        submissions = QuizSubmission.objects.filter(quiz=quiz).select_related("student", "quiz")
        serializer = QuizSubmissionSerializer(
            submissions, many=True, context=self.get_serializer_context()
        )
        return Response({"success": True, "data": serializer.data})


    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated])
    @transaction.atomic
    def submit(self, request, course_pk=None, pk=None):
        quiz = self.get_object()
        user = request.user
        answers = request.data.get("answers", [])
        warnings_count = request.data.get("warnings_count", 0)

        try:
            submission = QuizSubmission.objects.get(quiz=quiz, student=user)
        except QuizSubmission.DoesNotExist:
            return Response(
                {
                    "success": False,
                    "error": {"message": "Quiz attempt has not been started."},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if submission.is_disqualified:
            return Response(
                {
                    "success": False,
                    "error": {
                        "message": "You are disqualified and cannot submit this quiz."
                    },
                    "data": QuizSubmissionSerializer(
                        submission, context=self.get_serializer_context()
                    ).data,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if submission.completed_at is not None:
            return Response(
                {
                    "success": False,
                    "error": {"message": "You have already submitted this quiz."},
                    "data": QuizSubmissionSerializer(
                        submission, context=self.get_serializer_context()
                    ).data,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Calculate score
        score = 0
        questions = {q.id: q for q in quiz.questions.all()}
        shuffled_ids = submission.shuffled_question_ids or []

        for ans in answers:
            q_id_or_index = ans.get("question_id")
            q_index = ans.get("question_index")
            selected = ans.get("selected_option")

            actual_q_uuid = None

            # 1. Try mapping by index if question_index is specified
            if q_index is not None:
                try:
                    idx = int(q_index)
                    if 0 <= idx < len(shuffled_ids):
                        actual_q_uuid = shuffled_ids[idx]
                except (ValueError, TypeError):
                    pass

            # 2. Try converting question_id to index if it's an integer, otherwise treat it as UUID
            if not actual_q_uuid and q_id_or_index is not None:
                try:
                    idx = int(q_id_or_index)
                    if 0 <= idx < len(shuffled_ids):
                        actual_q_uuid = shuffled_ids[idx]
                except (ValueError, TypeError):
                    # Not an integer index, must be the direct question ID/UUID string
                    actual_q_uuid = q_id_or_index

            if not actual_q_uuid:
                continue

            try:
                import uuid

                q_uuid = (
                    uuid.UUID(str(actual_q_uuid))
                    if isinstance(actual_q_uuid, str)
                    else actual_q_uuid
                )
            except (ValueError, TypeError):
                continue

            if q_uuid in questions:
                correct = questions[q_uuid].correct_option
                if correct == selected:
                    score += 1

        submission.score = score
        submission.total_questions = len(questions)
        submission.warnings_count = warnings_count
        submission.completed_at = timezone.now()
        # Persist the student's answers for answer sheet review
        submission.student_answers = answers
        submission.save()

        # Send SMS Pass/Fail notification based on pass mark percentage setting
        try:
            from apps.core.models import SiteSettings
            from apps.core.notification_service import dispatch_notification
            
            total_q = submission.total_questions or 1
            percentage_score = round((submission.score / total_q) * 100, 1)
            pass_mark = float(SiteSettings.get_settings().quiz_pass_percentage)

            ctx = {
                "quiz_name": quiz.title,
                "course_name": quiz.course.title if getattr(quiz, "course", None) else quiz.title,
                "score": str(percentage_score),
                "student_name": user.get_full_name() or user.email,
            }

            if percentage_score >= pass_mark:
                dispatch_notification("SMS_QUIZ_RESULT_PASS", user=user, context=ctx)
            else:
                dispatch_notification("SMS_QUIZ_RESULT_FAIL", user=user, context=ctx)
        except Exception as e:
            logger.error(f"Error sending quiz result SMS: {str(e)}")

        # Check and automatically issue certificate if student has met all course requirements
        try:
            from apps.enrollments.models import Enrollment, check_and_issue_certificate
            enrollment = Enrollment.objects.filter(student=user, course=quiz.course).first()
            if enrollment:
                check_and_issue_certificate(enrollment)
        except Exception as e:
            logger.error(f"Error checking certificate on quiz submission: {str(e)}")

        # Prepare and send response with required fields
        data = QuizSubmissionSerializer(
            submission, context=self.get_serializer_context()
        ).data
        data.update(
            {
                "score": submission.score,
                "correct_count": submission.score,
                "total_questions": submission.total_questions,
                "warnings_count": submission.warnings_count,
                "is_disqualified": submission.is_disqualified,
            }
        )

        return Response(
            {"success": True, "message": "Quiz submitted successfully.", "data": data}
        )


class QuizQuestionViewSet(viewsets.ModelViewSet):
    """ViewSet for Quiz Questions."""

    serializer_class = QuizQuestionSerializer
    permission_classes = [IsCourseInstructorOrAdmin]
    pagination_class = None

    def get_queryset(self):  # type: ignore
        quiz_id = self.kwargs.get("quiz_pk")
        return QuizQuestion.objects.filter(quiz_id=quiz_id)

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)
        return Response({"success": True, "data": serializer.data})

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return Response({"success": True, "data": serializer.data})

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(
            instance, data=request.data, partial=kwargs.get("partial", False)
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            {
                "success": True,
                "message": "Question updated successfully.",
                "data": serializer.data,
            }
        )

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        quiz_id = self.kwargs.get("quiz_pk")
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(quiz_id=quiz_id)
        return Response(
            {
                "success": True,
                "message": "Question created successfully.",
                "data": serializer.data,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=False, methods=["post"], url_path="validate-bulk")
    def validate_bulk(self, request, *args, **kwargs):
        """
        Validates an uploaded Excel or CSV file containing questions without saving to database.
        Returns preview of valid rows and detailed row-by-row error diagnostics.
        """
        uploaded_file = request.FILES.get("file")
        if not uploaded_file:
            return Response(
                {"success": False, "message": "No file uploaded. Please provide a CSV or Excel file."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            result = parse_and_validate_quiz_file(uploaded_file, uploaded_file.name)
            return Response(result, status=status.HTTP_200_OK)
        except Exception as e:
            return Response(
                {"success": False, "message": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=["post"], url_path="bulk-import")
    @transaction.atomic
    def bulk_import(self, request, *args, **kwargs):
        """
        Bulk creates questions for the quiz.
        Can accept either a file or a JSON payload of pre-validated questions.
        """
        quiz_id = self.kwargs.get("quiz_pk")
        try:
            quiz = Quiz.objects.get(id=quiz_id)
        except Quiz.DoesNotExist:
            return Response(
                {"success": False, "message": "Quiz not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        questions_to_create = []

        # Option A: Direct file upload
        if "file" in request.FILES:
            uploaded_file = request.FILES["file"]
            result = parse_and_validate_quiz_file(uploaded_file, uploaded_file.name)
            raw_questions = result.get("valid_questions", [])
            if not raw_questions:
                return Response(
                    {
                        "success": False,
                        "message": "No valid questions found in the file to import.",
                        "errors": result.get("errors", []),
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
        # Option B: JSON payload with pre-validated questions list
        elif "questions" in request.data:
            raw_questions = request.data.get("questions", [])
            if not isinstance(raw_questions, list) or not raw_questions:
                return Response(
                    {"success": False, "message": "Questions list is empty or invalid."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        else:
            return Response(
                {"success": False, "message": "Please provide either a 'file' or 'questions' list."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        for q in raw_questions:
            q_type = q.get("question_type", QuizQuestion.QuestionType.MCQ)
            if q_type not in [QuizQuestion.QuestionType.MCQ, QuizQuestion.QuestionType.TRUE_FALSE]:
                q_type = QuizQuestion.QuestionType.MCQ

            questions_to_create.append(
                QuizQuestion(
                    quiz=quiz,
                    question_type=q_type,
                    question_text=str(q.get("question_text", "")).strip(),
                    option_a=str(q.get("option_a", "")).strip(),
                    option_b=str(q.get("option_b", "")).strip(),
                    option_c=str(q.get("option_c", "")).strip() if q_type == QuizQuestion.QuestionType.MCQ else "",
                    option_d=str(q.get("option_d", "")).strip() if q_type == QuizQuestion.QuestionType.MCQ else "",
                    correct_option=str(q.get("correct_option", "A")).strip().upper(),
                )
            )

        created_instances = QuizQuestion.objects.bulk_create(questions_to_create)

        return Response(
            {
                "success": True,
                "message": f"Successfully imported {len(created_instances)} questions.",
                "imported_count": len(created_instances),
            },
            status=status.HTTP_201_CREATED,
        )


class MyQuizSubmissionsViewSet(viewsets.ReadOnlyModelViewSet):
    """ViewSet for students to fetch their own quiz submissions."""

    serializer_class = QuizSubmissionSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["quiz", "quiz__course", "student"]

    def get_queryset(self):  # type: ignore
        user = self.request.user
        if not user.is_authenticated:
            return QuizSubmission.objects.none()
        if user.is_admin_user: # type: ignore
            return QuizSubmission.objects.all().select_related(
                "quiz", "quiz__course", "student"
            )
        if user.is_instructor: # type: ignore
            return QuizSubmission.objects.filter(
                Q(student=user)
                | Q(quiz__course__instructor=user)
                | Q(quiz__course__coordinators=user)
            ).distinct().select_related("quiz", "quiz__course", "student")
        return QuizSubmission.objects.filter(student=user).select_related(
            "quiz", "quiz__course"
        )

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)
        return Response({"success": True, "data": serializer.data})

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return Response({"success": True, "data": serializer.data})


from rest_framework.exceptions import PermissionDenied
import os


class CourseMaterialViewSet(viewsets.ModelViewSet):
    """ViewSet for Course Materials."""

    serializer_class = CourseMaterialSerializer
    pagination_class = None

    def get_permissions(self):
        if self.action in [
            "create",
            "update",
            "partial_update",
            "destroy",
            "bulk_delete",
        ]:
            return [IsAuthenticated(), IsCourseInstructorOrAdmin()]
        return [IsAuthenticated()]

    def get_queryset(self):  # type: ignore
        course_id = self.kwargs.get("course_pk")
        user = self.request.user

        from apps.enrollments.models import Enrollment
        from django.shortcuts import get_object_or_404

        course = get_object_or_404(Course, id=course_id)

        is_enrolled = Enrollment.objects.filter(student=user, course=course).exists()
        is_instructor = course.instructor == user or course.coordinators.filter(id=user.id).exists()
        is_admin = user.role == "ADMIN"  # type: ignore

        if not (is_enrolled or is_instructor or is_admin):
            raise PermissionDenied(
                "You must be enrolled in this course to access materials."
            )

        return CourseMaterial.objects.filter(course=course)

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)
        return Response({"success": True, "data": serializer.data})

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return Response({"success": True, "data": serializer.data})

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        course_id = self.kwargs.get("course_pk")
        from django.shortcuts import get_object_or_404

        course = get_object_or_404(Course, id=course_id)

        # Verify permissions
        is_coord = course.coordinators.filter(id=request.user.id).exists()
        if course.instructor != request.user and not is_coord and not request.user.is_admin_user:
            raise PermissionDenied(
                "You do not have permission to upload materials to this course."
            )

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # Calculate size & type
        file_obj = request.data.get("file")
        file_size = file_obj.size
        ext = os.path.splitext(file_obj.name)[1].lower()

        if ext in [".pdf"]:
            file_type = "PDF"
        elif ext in [".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp"]:
            file_type = "IMAGE"
        elif ext in [".doc", ".docx", ".odt"]:
            file_type = "WORD"
        elif ext in [".xls", ".xlsx", ".ods"]:
            file_type = "EXCEL"
        elif ext in [".ppt", ".pptx"]:
            file_type = "POWERPOINT"
        elif ext in [".txt"]:
            file_type = "TEXT"
        elif ext in [".zip", ".rar"]:
            file_type = "ARCHIVE"
        else:
            file_type = "OTHER"

        serializer.save(
            course=course,
            uploaded_by=request.user,
            file_size=file_size,
            file_type=file_type,
        )
        return Response(
            {
                "success": True,
                "message": "Material uploaded successfully.",
                "data": serializer.data,
            },
            status=status.HTTP_201_CREATED,
        )

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(
            instance, data=request.data, partial=kwargs.get("partial", False)
        )
        serializer.is_valid(raise_exception=True)

        # Calculate size & type if file changed
        file_obj = request.data.get("file")
        if file_obj:
            file_size = file_obj.size
            ext = os.path.splitext(file_obj.name)[1].lower()

            if ext in [".pdf"]:
                file_type = "PDF"
            elif ext in [".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp"]:
                file_type = "IMAGE"
            elif ext in [".doc", ".docx", ".odt"]:
                file_type = "WORD"
            elif ext in [".xls", ".xlsx", ".ods"]:
                file_type = "EXCEL"
            elif ext in [".ppt", ".pptx"]:
                file_type = "POWERPOINT"
            elif ext in [".txt"]:
                file_type = "TEXT"
            elif ext in [".zip", ".rar"]:
                file_type = "ARCHIVE"
            else:
                file_type = "OTHER"

            # Delete old file
            if instance.file:
                instance.file.delete(save=False)

            serializer.save(file_size=file_size, file_type=file_type)
        else:
            serializer.save()

        return Response(
            {
                "success": True,
                "message": "Material updated successfully.",
                "data": serializer.data,
            }
        )

    def perform_destroy(self, instance):
        # Delete file from storage
        if instance.file:
            instance.file.delete(save=False)
        instance.delete()

    @action(detail=False, methods=["post"], url_path="bulk-delete")
    @transaction.atomic
    def bulk_delete(self, request, *args, **kwargs):
        course_id = self.kwargs.get("course_pk")
        from django.shortcuts import get_object_or_404

        course = get_object_or_404(Course, id=course_id)

        # Manually verify permissions
        is_coord = course.coordinators.filter(id=request.user.id).exists()
        if course.instructor != request.user and not is_coord and not request.user.is_admin_user:
            raise PermissionDenied(
                "You do not have permission to delete materials for this course."
            )

        material_ids = request.data.get("ids", [])
        if not material_ids:
            return Response(
                {"success": False, "message": "No material IDs provided."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        materials = CourseMaterial.objects.filter(course=course, id__in=material_ids)
        deleted_count = 0
        for mat in materials:
            if mat.file:
                mat.file.delete(save=False)
            mat.delete()
            deleted_count += 1

        return Response(
            {
                "success": True,
                "message": f"Successfully deleted {deleted_count} materials.",
            }
        )


class AnswerSheetView(APIView):
    """
    Returns a detailed answer sheet for a quiz submission.
    Accessible by the student who took the quiz, the course instructor, or an admin.
    Includes each question, the student's selected answer, and the correct answer.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, pk=None):
        try:
            submission = QuizSubmission.objects.select_related(
                "quiz", "quiz__course", "student"
            ).get(pk=pk)
        except QuizSubmission.DoesNotExist:
            return Response(
                {"success": False, "error": {"message": "Submission not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        user = request.user
        is_student = submission.student == user
        is_instructor = (
            submission.quiz.course.instructor == user
            or submission.quiz.course.coordinators.filter(id=user.id).exists()
        )
        is_admin = user.is_admin_user  # type: ignore

        if not (is_student or is_instructor or is_admin):
            return Response(
                {
                    "success": False,
                    "error": {
                        "message": "You do not have permission to view this answer sheet."
                    },
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        if submission.completed_at is None and not (is_instructor or is_admin):
            return Response(
                {
                    "success": False,
                    "error": {"message": "This quiz has not been completed yet."},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Build answer map: question_id -> selected_option
        answer_map: dict = {}
        for ans in (submission.student_answers or []):
            q_id = ans.get("question_id")
            selected = ans.get("selected_option")
            if q_id and selected:
                answer_map[str(q_id)] = selected

        questions = QuizQuestion.objects.filter(
            quiz=submission.quiz
        ).order_by("created_at")

        answer_sheet = []
        if not is_student or submission.quiz.show_question_breakdown:
            for idx, q in enumerate(questions, start=1):
                q_id_str = str(q.id)
                selected = answer_map.get(q_id_str, None)
                is_correct = selected == q.correct_option if selected else False
                answer_sheet.append(
                    {
                        "index": idx,
                        "question_id": q_id_str,
                        "question_type": q.question_type,
                        "question_text": q.question_text,
                        "option_a": q.option_a,
                        "option_b": q.option_b,
                        "option_c": q.option_c,
                        "option_d": q.option_d,
                        "correct_option": q.correct_option,
                        "selected_option": selected,
                        "is_correct": is_correct,
                        "is_skipped": selected is None,
                    }
                )

        return Response(
            {
                "success": True,
                "data": {
                    "submission_id": str(submission.id),
                    "quiz_title": submission.quiz.title,
                    "course_title": submission.quiz.course.title,
                    "student_name": submission.student.get_full_name(),
                    "student_email": submission.student.email,
                    "score": submission.score,
                    "total_questions": submission.total_questions,
                    "warnings_count": submission.warnings_count,
                    "is_disqualified": submission.is_disqualified,
                    "started_at": submission.started_at,
                    "completed_at": submission.completed_at,
                    "can_view_question_breakdown": (
                        not is_student or submission.quiz.show_question_breakdown
                    ),
                    "answer_sheet": answer_sheet,
                },
            }
        )


class QuestionSheetView(APIView):
    """
    Returns the full question paper for a quiz.
    Students get questions without correct answers.
    Instructors and admins also see the correct answers.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, pk=None):
        try:
            quiz = Quiz.objects.select_related("course").get(pk=pk)
        except Quiz.DoesNotExist:
            return Response(
                {"success": False, "error": {"message": "Quiz not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        user = request.user
        is_instructor = (
            quiz.course.instructor == user
            or quiz.course.coordinators.filter(id=user.id).exists()
        )
        is_admin = user.is_admin_user  # type: ignore
        is_privileged = is_instructor or is_admin

        # Students must be enrolled
        if not is_privileged:
            from apps.enrollments.models import Enrollment

            if not Enrollment.objects.filter(student=user, course=quiz.course).exists():
                return Response(
                    {
                        "success": False,
                        "error": {
                            "message": "You must be enrolled in this course to download the question sheet."
                        },
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

        questions = QuizQuestion.objects.filter(quiz=quiz).order_by("created_at")

        question_list = []
        for idx, q in enumerate(questions, start=1):
            entry = {
                "index": idx,
                "question_id": str(q.id),
                "question_type": q.question_type,
                "question_text": q.question_text,
                "option_a": q.option_a,
                "option_b": q.option_b,
                "option_c": q.option_c,
                "option_d": q.option_d,
            }
            if is_privileged:
                entry["correct_option"] = q.correct_option
            question_list.append(entry)

        return Response(
            {
                "success": True,
                "data": {
                    "quiz_id": str(quiz.id),
                    "quiz_title": quiz.title,
                    "course_title": quiz.course.title,
                    "duration_minutes": quiz.duration_minutes,
                    "total_questions": len(question_list),
                    "questions": question_list,
                },
            }
        )
