/* eslint-disable @typescript-eslint/no-explicit-any */
export interface User {
    id: string;
    email: string;
    first_name: string;
    last_name: string;
    full_name?: string;
    role: 'STUDENT' | 'INSTRUCTOR' | 'ADMIN';
    bio?: string;
    profile_picture?: string;
    phone_number?: string;
    phone_verified?: boolean;
    organization_name?: string;
    employee_id?: string;
    email_verified: boolean;
    is_active?: boolean;
    date_joined?: string;
    last_login?: string | null;
}

export interface CreateInstructorRequest {
    reason: string;
    qualifications: string;
    teaching_interests: string
}

export interface InstructorRequest {
    id: string;
    user: string;
    user_email: string;
    user_name: string;
    status: 'PENDING' | 'APPROVED' | 'REJECTED';
    reason: string;
    qualifications: string;
    teaching_interests: string;
    reviewed_by: string | null;
    reviewed_by_email: string | null;
    review_notes: string;
    created_at: string;
    updated_at: string;
    reviewed_at: string | null;
}

export interface InstructorRequestsResponse {
    count: number;
    next: string | null;
    previous: string | null;
    results: {
        success: boolean;
        data: InstructorRequest[];
    }
}

export interface InstructorRequestDetailResponse {
    success: boolean;
    data: InstructorRequest;
}

// Category Management Types
export interface Category {
    id: string;
    name: string;
    slug: string;
    description: string;
    icon?: string;
    is_active: boolean;
    course_count: number;
    created_at: string;
}

export interface CategoryListResponse {
    count: number;
    next: string | null;
    previous: string | null;
    results: Category[];
}

export type CategoryDetailResponse = Category;

// Course Management Types

export type DifficultyLevel = 'BEGINNER' | 'INTERMEDIATE' | 'ADVANCED';
export type DeliveryMode = 'ONLINE' | 'OFFLINE' | 'BOTH';
export type CourseStatus = 'DRAFT' | 'PENDING' | 'APPROVED' | 'REJECTED' | 'PUBLISHED';
export type LessonType = 'VIDEO' | 'AUDIO' | 'LIVE' | 'TEXT' | 'QUIZ' | 'ASSIGNMENT' | 'RESOURCE';

export interface CoursesSummary {
    id: string;
    title: string;
    slug: string;
    short_description: string;
    instructor_name: string;
    category_name: string;
    difficulty_level: DifficultyLevel;
    delivery_mode: DeliveryMode;
    price: string;
    is_free: boolean;
    thumbnail?: string;
    who_can_join: string;
    duration_hours: number;
    total_classes: number;
    status: CourseStatus;
    is_featured: boolean;
    featured_order: number | null;
    enrollment_count: number;
    average_rating: string;
    total_reviews: number;
    total_sections: number;
    available_seats: number;
    total_seats: number;
    is_admission_open: boolean;
    is_full: boolean;
    class_starts: string | null;
    admission_deadline: string | null;
    schedule: string;
    venue: string;
    created_at: string;
    published_at: string | null;
}


export interface CourseListResponse {
    count: number;
    next: string | null;
    previous: string | null;
    results: {
        success: boolean;
        data: CoursesSummary[];
    };
}

export interface LessonSummary {
    id: string;
    title: string;
    lesson_type: LessonType;
    video_duration?: number;
    has_audio: boolean;
    is_preview: boolean;
    is_completed: boolean;
    order: number;
}

export interface Section {
    id: string;
    course: string;
    title: string;
    description?: string;
    order: number;
    lessons: LessonSummary[];
    lesson_count: number;
    created_at: string;
}

export interface SectionCreateData {
    course: string;
    title: string;
    description?: string;
    order: number;
}

export interface CourseDetail {
    id: string;
    title: string;
    slug: string;
    description: string;
    short_description: string;
    instructor: User;
    coordinators?: User[];
    category: Category;
    difficulty_level: DifficultyLevel;
    delivery_mode: DeliveryMode;
    price: string;
    is_free: boolean;
    thumbnail?: string;
    preview_video?: string;
    duration_hours: number;
    total_classes: number;
    requirements: string;
    learning_outcomes: string;
    target_audience: string;
    who_can_join: string;
    status: CourseStatus;
    is_featured: boolean;
    featured_order: number | null;
    sections: Section[];
    materials?: CourseMaterial[];
    enrollment_count: number;
    average_rating: string;
    total_reviews: number;
    reviews: Review[];
    is_enrolled: boolean;
    total_sections: number;
    available_seats: number;
    total_seats: number;
    class_starts: string | null;
    admission_deadline: string | null;
    schedule: string;
    venue: string;
    is_admission_open: boolean;
    is_full: boolean;
    announcements?: CourseAnnouncement[];
    created_at: string;
    updated_at: string;
    published_at: string | null;
}

export interface CourseDetailResponse {
    success: boolean;
    data: CourseDetail;
}

// Course Create/Update Types
export interface CourseCreateUpdateData {
    title: string;
    description: string;
    short_description: string;
    category: string;
    difficulty_level: DifficultyLevel;
    delivery_mode: DeliveryMode;
    price: string | number;
    thumbnail?: File | string | null;
    preview_video?: string;
    duration_hours: number;
    total_classes: number;
    requirements: string;
    learning_outcomes: string;
    target_audience: string;
    who_can_join: string;
    class_starts: string | null;
    admission_deadline: string | null;
    schedule: string;
    venue: string;
    total_seats: number;
    available_seats?: number;
    status?: CourseStatus;
}

// Course Capacity Management
export interface CourseCapacity {
    total_seats: number;
    available_seats: number;
    enrollment_count: number;
    is_full: boolean;
    occupancy_rate: number;
}

// Lesson Management Types
export interface Lesson {
    id: string;
    section: string;
    section_id: string;
    title: string;
    description?: string;
    lesson_type: LessonType;
    video_url?: string;
    video_duration?: number;
    has_audio: boolean;
    content?: string;
    resources?: string | null;
    quiz_data?: any;
    is_preview: boolean;
    is_completed: boolean;
    order: number;
    created_at: string;
    updated_at: string;
}

export interface LessonCreateUpdateData {
    section: string;
    title: string;
    lesson_type: LessonType;
    content?: string;
    video_url?: string;
    video_duration?: number;
    resources?: File | string | null;
    audio_file?: File;
    is_preview: boolean;
    order: number;
}

// Review Management Types
export interface Review {
    id: string;
    course: CoursesSummary; // Changed from string to CoursesSummary
    student: string;
    student_name: string;
    student_email: string;
    rating: number;
    review_text?: string;
    created_at: string;
    updated_at: string;
}

export interface ReviewCreateUpdateData {
    course: string;
    rating: number;
    review_text?: string;
}

// Schedule and Venue Types
export interface CourseSchedule {
    class_starts: string | null;
    admission_deadline: string | null;
    schedule: string;
    venue: string;
}

// Filter and Query Types
export interface CourseFilters {
    category?: string;
    difficulty_level?: DifficultyLevel;
    delivery_mode?: DeliveryMode;
    is_free?: boolean;
    status?: CourseStatus;
    venue?: string;
    search?: string;
    ordering?: string;
    page?: number;
    page_size?: number;
}

// Dashboard/Statistics Types
export interface CourseStatistics {
    total_enrollments: number;
    average_rating: number;
    total_reviews: number;
    total_classes: number;
    available_seats: number;
    total_seats: number;
    occupancy_percentage: number;
    days_until_deadline?: number;
    days_until_start?: number;
}

// Admin Course Review Types
export interface CourseReviewData {
    status: 'APPROVED' | 'PUBLISHED' | 'REJECTED';
    review_notes: string;
}

// Enrollment Status
export interface EnrollmentStatus {
    is_enrolled: boolean;
    enrollment_date?: string;
    completion_percentage?: number;
}

export interface Enrollment {
    id: string;
    course: CoursesSummary;
    student_name: string;
    student: User;
    progress_percentage?: string;
    enrolled_at: string;
    last_accessed: string;
    completed_at: string | null;
    completed_lessons: number;
    quiz_submissions?: QuizSubmission[];
}


export interface PaginatedResponse<T> {
    count: number;
    next: string | null;
    previous: string | null;
    results: T;
}

export interface Payment {
    id: string;
    user: string;
    user_email: string;
    course: string;
    course_title: string;
    course_price?: string;
    course_thumbnail?: string;
    course_slug?: string;
    amount: string;
    currency: string;
    status: 'PENDING' | 'COMPLETED' | 'FAILED' | 'REFUNDED';
    transaction_id?: string;
    sender_number?: string;
    payment_method: string;
    created_at: string;
    completed_at?: string;
    metadata?: {
        student_name?: string;
        course_title?: string;
        promo_code?: string;
        original_price?: string | number;
        discount_percentage?: string | number;
        discount_amount?: string | number;
        rejection_reason?: string;
        [key: string]: any;
    };
}

export interface PaymentCreateData {
    course: string;
    amount: string | number;
    currency: string;
    payment_method: 'BKASH' | 'BANGLA_QR';
    transaction_id?: string;
    sender_number?: string;
    promo_code?: string;
    metadata?: any;
}

export interface ApiResponse<T> {
    success: boolean;
    message?: string;
    data: T;
    error?: {
        code: string;
        message: string;
        details?: Record<string, any>;
    };
}

export interface ErrorResponse {
    success: boolean;
    error: {
        code: string;
        message: string;
        details?: Record<string, any>;
    };
}

export interface PasswordResetRequestData {
    email: string;
}

export interface PasswordResetConfirmData {
    token: string;
    new_password: string;
    new_password_confirm: string;
}

export interface SiteSettings {
    bkash_merchant_number: string;
    bkash_qr_code: string | null;
    bangla_qr_code: string | null;
    quiz_pass_percentage?: number;
    greenweb_sms_token?: string;
    campus_tour_video?: string | null;
    campus_tour_thumbnail?: string | null;
    campus_tour_heading?: string | null;
    campus_tour_subtext?: string | null;
    album_heading?: string | null;
    album_subtext?: string | null;
    updated_at: string;
}

export interface AlbumPhoto {
    id: string;
    title: string;
    caption: string;
    image: string;
    order: number;
    is_active: boolean;
    created_at: string;
    updated_at: string;
    created_by?: string;
    created_by_detail?: { full_name: string } | null;
}

export interface SpecialOffer {
    id: string;
    title: string;
    subtitle: string;
    description: string;
    image: string;
    cta_text: string;
    target_url: string;
    badge_text: string;
    start_date: string | null;
    end_date: string | null;
    display_order: number;
    is_published: boolean;
    is_active: boolean;
    created_at: string;
    updated_at: string;
    created_by: string | null;
}


// Career Management Types
export type JobType = 'FULL_TIME' | 'PART_TIME' | 'CONTRACT' | 'INTERNSHIP';
export type JobApplicationStatus = 'PENDING' | 'REVIEWED' | 'ACCEPTED' | 'REJECTED';

export interface Job {
    id: string;
    title: string;
    description: string;
    requirements: string;
    location: string;
    job_type: JobType;
    salary_range: string;
    closing_date: string | null;
    is_active: boolean;
    is_expired: boolean;
    created_at: string;
    updated_at: string;
}

export interface JobApplication {
    id: string;
    job: string;
    job_title: string;
    user: string;
    user_email: string;
    user_full_name?: string;
    user_phone?: string;
    user_picture?: string;
    cv_file: string;
    cover_letter: string;
    status: JobApplicationStatus;
    applied_at: string;
}

export interface JobCreateUpdateData {
    title: string;
    description: string;
    requirements: string;
    location: string;
    job_type: JobType;
    salary_range?: string;
    closing_date?: string | null;
    is_active: boolean;
}

export interface CourseAnnouncement {
    id: string;
    course: string;
    title: string;
    course_title?: string;
    content: string;
    is_visible: boolean;
    start_date: string | null;
    end_date: string | null;
    created_at: string;
    updated_at: string;
    created_by: string;
    created_by_detail?: User;
}

export interface CourseAnnouncementCreateUpdateData {
    title: string;
    content: string;
    is_visible: boolean;
    start_date: string | null;
    end_date: string | null;
}

export interface Announcement {
    id: string;
    title: string;
    content: string;
    is_visible: boolean;
    start_date: string | null;
    end_date: string | null;
    created_at: string;
    updated_at: string;
    created_by: string;
    created_by_detail?: { full_name: string } | null;
}

export interface AnnouncementCreateUpdateData {
    title: string;
    content: string;
    is_visible: boolean;
    start_date: string | null;
    end_date: string | null;
}

export interface NewsTickerItem {
    id: string;
    text: string;
    link?: string | null;
    color: string;
    is_visible: boolean;
    order: number;
    start_date: string | null;
    end_date: string | null;
    created_at: string;
    updated_at: string;
    created_by: string;
    created_by_detail?: { full_name: string } | null;
}

export interface NewsTickerItemCreateUpdateData {
    text: string;
    link?: string | null;
    color: string;
    is_visible: boolean;
    order: number;
    start_date: string | null;
    end_date: string | null;
}

// Quiz Types
export interface Quiz {
    id: string;
    course: string;
    title: string;
    pin_code: string;
    duration_minutes: number;
    expires_at: string | null;
    show_question_breakdown: boolean;
    is_expired: boolean;
    question_count: number;
    created_at: string;
    updated_at: string;
}

export interface QuizQuestion {
    id: string;
    quiz: string;
    question_type?: 'MCQ' | 'TRUE_FALSE';
    question_text: string;
    option_a: string;
    option_b: string;
    option_c?: string;
    option_d?: string;
    correct_option: 'A' | 'B' | 'C' | 'D';
    created_at: string;
}

export interface QuizSubmission {
    id: string;
    quiz: string;
    quiz_title: string;
    course: string;
    course_title: string;
    student: string;
    student_name: string;
    student_email: string;
    score: number;
    total_questions: number;
    warnings_count: number;
    is_disqualified: boolean;
    disqualification_reason: string;
    disqualified_at: string | null;
    started_at: string;
    completed_at: string | null;
    can_view_question_breakdown: boolean;
    shuffled_question_ids: string[];
    student_answers: Array<{ question_id: string; selected_option: string }>;
    questions?: QuizQuestion[];  // Optional, only included in detail view
}

export interface CourseMaterial {
    id: string;
    course: string;
    title: string;
    file: string | null;
    file_size: number;
    file_size_formatted: string;
    file_type: 'PDF' | 'IMAGE' | 'WORD' | 'EXCEL' | 'POWERPOINT' | 'TEXT' | 'ARCHIVE' | 'OTHER';
    uploaded_at: string;
    uploaded_by: string;
    uploaded_by_name: string;
}

export interface PromoCode {
    id: string;
    code: string;
    discount_percentage: number;
    valid_from: string;
    valid_until: string;
    max_uses: number | null;
    uses_count: number;
    is_active: boolean;
    courses: string[];
    courses_detail?: Array<{ id: string; title: string }>;
    created_at?: string;
    updated_at?: string;
}

export interface PromoCodeValidateResponse {
    success: boolean;
    message: string;
    data: {
        id: string;
        code: string;
        discount_percentage: number;
        original_price: number;
        discount_amount: number;
        final_price: number;
    };
}

export interface UserDetailEnrollment {
    id: string;
    course_id: string;
    course_title: string;
    course_slug?: string;
    course_thumbnail?: string | null;
    course_price: string;
    delivery_mode: string;
    instructor_name: string;
    category_name: string;
    progress_percentage: number;
    completed_lessons_count: number;
    total_lessons_count: number;
    enrolled_at: string;
    last_accessed: string;
    completed_at: string | null;
    is_completed: boolean;
    certificate?: {
        id: string;
        certificate_number: string;
        issued_at: string;
    } | null;
}

export interface UserDetailQuizSubmission {
    id: string;
    quiz_id: string;
    quiz_title: string;
    course_id: string;
    course_title: string;
    score: number;
    total_marks: number;
    percentage: number;
    passed: boolean;
    is_disqualified: boolean;
    disqualification_reason?: string | null;
    warnings_count: number;
    copy_count: number;
    blur_count: number;
    fullscreen_exit_count: number;
    attempt_number: number;
    started_at?: string;
    submitted_at?: string;
    completed_at?: string | null;
}

export interface UserDetailPayment {
    id: string;
    course_id: string;
    course_title: string;
    amount: number;
    payment_method: string;
    transaction_id: string;
    sender_number: string;
    status: 'PENDING' | 'COMPLETED' | 'REJECTED' | 'FAILED' | 'REFUNDED';
    metadata?: any;
    created_at: string;
    completed_at?: string | null;
}

export interface UserDetailStats {
    total_enrollments: number;
    completed_courses: number;
    in_progress_courses: number;
    total_quizzes_taken: number;
    average_quiz_score: number;
    total_spent: number;
}

export interface AdminUserFullDetail {
    user: User;
    stats: UserDetailStats;
    enrollments: UserDetailEnrollment[];
    quiz_submissions: UserDetailQuizSubmission[];
    payments: UserDetailPayment[];
}
