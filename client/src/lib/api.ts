/* eslint-disable @typescript-eslint/no-explicit-any */
import axios, { type AxiosResponse, type InternalAxiosRequestConfig } from 'axios';
import type {
    CreateInstructorRequest,
    User,
    Category,
    CategoryListResponse,
    CategoryDetailResponse,
    CourseDetail,
    CourseListResponse,
    CourseDetailResponse,
    CoursesSummary,
    Section,
    Lesson,
    Review,
    ApiResponse,
    // PaginatedResponse,
    ReviewCreateUpdateData,
    SectionCreateData,
    LessonCreateUpdateData,
    // CourseCreateUpdateData,
    Payment,
    PaymentCreateData,
    Enrollment,
    PaginatedResponse,
    PasswordResetRequestData,
    PasswordResetConfirmData,
    Job,
    JobApplication,
    JobCreateUpdateData,
    JobApplicationStatus,
    CourseMaterial,
    PromoCode,
    PromoCodeValidateResponse,
    AlbumPhoto,
    SpecialOffer,
    AdminUserFullDetail,
    Quiz,
} from '../types';

const configuredApiUrl = import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, '');
const isLocalPreview =
    typeof window !== 'undefined' &&
    ['localhost', '127.0.0.1', '[::1]'].includes(window.location.hostname);
const API_URL = import.meta.env.PROD
    ? configuredApiUrl &&
        (!configuredApiUrl.includes('localhost') || isLocalPreview)
        ? configuredApiUrl
        : '/api/v1'
    : configuredApiUrl || 'http://localhost:8000/api/v1';

export const getMediaUrl = (path?: string | null): string => {
    if (!path) return '';
    if (path.startsWith('blob:') || path.startsWith('data:')) {
        return path;
    }
    let url = path;
    if (!url.startsWith('http://') && !url.startsWith('https://')) {
        const backendOrigin = API_URL.replace(/\/api\/v1\/?$/, '');
        url = `${backendOrigin}${url.startsWith('/') ? '' : '/'}${url}`;
    }
    // Upgrade http to https in production or when running on https
    if (typeof window !== 'undefined' && window.location.protocol === 'https:' && url.startsWith('http://')) {
        url = url.replace(/^http:\/\//, 'https://');
    }
    return url;
};

export const api = axios.create({
    baseURL: API_URL,
    headers: {
        'Content-Type': 'application/json',
    },
    timeout: 3000000,
});

type RetryableRequestConfig = InternalAxiosRequestConfig & { _retry?: boolean };

let refreshPromise: Promise<string> | null = null;

const clearStoredSession = () => {
    localStorage.removeItem('access_token');
    localStorage.removeItem('refresh_token');
    localStorage.removeItem('user');
};

const refreshAccessToken = async (): Promise<string> => {
    const refreshToken = localStorage.getItem('refresh_token');
    if (!refreshToken) throw new Error('No refresh token');

    const response = await axios.post(`${API_URL}${endpoints.auth.refresh}`, {
        refresh: refreshToken,
    });
    const access: unknown =
        response.data?.data?.tokens?.access ??
        response.data?.tokens?.access ??
        response.data?.access ??
        response.data?.data?.access;

    if (typeof access !== 'string' || !access) {
        throw new Error('The token refresh response did not include an access token.');
    }

    localStorage.setItem('access_token', access);
    return access;
};

api.interceptors.request.use(
    (config) => {
        const token = localStorage.getItem('access_token');
        if (token) config.headers.Authorization = `Bearer ${token}`;
        if (config.data instanceof FormData) {
            if (typeof (config.headers as any)?.delete === 'function') {
                (config.headers as any).delete('Content-Type');
            } else if (config.headers) {
                delete (config.headers as any)['Content-Type'];
            }
        }
        return config;
    },
    (error: unknown) => Promise.reject(error),
);

api.interceptors.response.use(
    (response) => response,
    async (error: unknown) => {
        if (!axios.isAxiosError(error) || error.response?.status !== 401 || !error.config) {
            return Promise.reject(error);
        }

        const originalRequest = error.config as RetryableRequestConfig;
        if (originalRequest._retry) return Promise.reject(error);
        originalRequest._retry = true;

        if (!refreshPromise) {
            refreshPromise = refreshAccessToken()
                .catch((refreshError: unknown) => {
                    clearStoredSession();
                    if (typeof window !== 'undefined' && window.location.pathname !== '/login') {
                        window.location.href = '/login';
                    }
                    throw refreshError;
                })
                .finally(() => {
                    refreshPromise = null;
                });
        }

        try {
            const accessToken = await refreshPromise;
            originalRequest.headers.Authorization = `Bearer ${accessToken}`;
            return api(originalRequest);
        } catch (refreshError) {
            return Promise.reject(refreshError);
        }
    }
);


export const endpoints = {
    auth: {
        register: '/accounts/register/',
        verifyEmail: '/accounts/verify-email/',
        resendVerification: '/accounts/resend-verification/',
        login: '/accounts/login/',
        refresh: '/accounts/token/refresh/',
        passwordReset: '/accounts/password/reset/',
        passwordResetConfirm: '/accounts/password/reset/confirm/',
    },
    profile: {
        get: '/accounts/profile/',
        update: '/accounts/profile/',
    },
    instructorRequests: {
        create: '/accounts/instructor-requests/',
        list: '/accounts/instructor-requests/',
        review: (id: string) => `/accounts/instructor-requests/${id}/review/`,
        detail: (id: string) => `/accounts/instructor-requests/${id}/`,
    },
    users: {
        detail: (id: string) => `/accounts/users/${id}/`,
        updateRole: (id: string) => `/accounts/users/${id}/update_role/`,
    },
    courses: {
        list: '/courses/courses/',
        create: '/courses/courses/',
        myCourses: '/courses/my-courses/',
        detail: (id: string) => `/courses/courses/${id}/`,
        update: (id: string) => `/courses/courses/${id}/`,
        delete: (id: string) => `/courses/courses/${id}/`,
        submit: (id: string) => `/courses/courses/${id}/submit_for_review/`,
        review: (id: string) => `/courses/courses/${id}/review/`,
        publish: (id: string) => `/courses/courses/${id}/publish/`,
        unpublish: (id: string) => `/courses/courses/${id}/unpublish/`,
        featured: '/courses/courses/featured/',
        featuredStatus: (id: string) => `/courses/courses/${id}/featured-status/`,
        announcements: (courseId: string) => `/courses/courses/${courseId}/announcements/`,
        announcementDetail: (id: string) => `/courses/course-announcements/${id}/`,
        listAnnouncements: '/courses/course-announcements/',
    },
    categories: {
        list: '/courses/categories/',
        create: '/courses/categories/',
        detail: (id: string) => `/courses/categories/${id}/`,
        update: (id: string) => `/courses/categories/${id}/`,
        delete: (id: string) => `/courses/categories/${id}/`,
    },
    sections: {
        list: (courseId: string) => `/courses/courses/${courseId}/sections/`,
        create: (courseId: string) => `/courses/courses/${courseId}/sections/`,
        detail: (courseId: string, sectionId: string) =>
            `/courses/courses/${courseId}/sections/${sectionId}/`,
        update: (courseId: string, sectionId: string) =>
            `/courses/courses/${courseId}/sections/${sectionId}/`,
        delete: (courseId: string, sectionId: string) =>
            `/courses/courses/${courseId}/sections/${sectionId}/`,
    },
    lessons: {
        list: (courseId: string, sectionId: string) =>
            `/courses/courses/${courseId}/sections/${sectionId}/lessons/`,
        create: (courseId: string, sectionId: string) =>
            `/courses/courses/${courseId}/sections/${sectionId}/lessons/`,
        detail: (courseId: string, sectionId: string, lessonId: string) =>
            `/courses/courses/${courseId}/sections/${sectionId}/lessons/${lessonId}/`,
        update: (courseId: string, sectionId: string, lessonId: string) =>
            `/courses/courses/${courseId}/sections/${sectionId}/lessons/${lessonId}/`,
        delete: (courseId: string, sectionId: string, lessonId: string) =>
            `/courses/courses/${courseId}/sections/${sectionId}/lessons/${lessonId}/`,
        toggleComplete: (courseId: string, sectionId: string, lessonId: string) =>
            `/courses/courses/${courseId}/sections/${sectionId}/lessons/${lessonId}/toggle-complete/`,
        audio: (courseId: string, sectionId: string, lessonId: string) =>
            `/courses/courses/${courseId}/sections/${sectionId}/lessons/${lessonId}/audio/`,
    },
    enrollments: {
        enroll: '/enrollments/enrollments/',
        list: '/enrollments/enrollments/',
        detail: (id: string) => `/enrollments/enrollments/${id}/`,
        markComplete: (progressId: string) =>
            `/enrollments/progress/${progressId}/mark_complete/`,
    },
    reviews: {
        list: (courseId: string) => `/courses/courses/${courseId}/reviews/`,
        create: (courseId: string) => `/courses/courses/${courseId}/reviews/`,
        detail: (courseId: string, reviewId: string) =>
            `/courses/courses/${courseId}/reviews/${reviewId}/`,
        update: (courseId: string, reviewId: string) =>
            `/courses/courses/${courseId}/reviews/${reviewId}/`,
        delete: (courseId: string, reviewId: string) =>
            `/courses/courses/${courseId}/reviews/${reviewId}/`,
    },
    analytics: {
        instructor: '/analytics/instructor/',
        admin: '/analytics/admin/',
    },
    payments: {
        list: '/payments/payments/',
        create: '/payments/payments/',
        detail: (id: string) => `/payments/payments/${id}/`,
        approve: (id: string) => `/payments/payments/${id}/approve/`,
        reject: (id: string) => `/payments/payments/${id}/reject/`,
        promoCodes: {
            list: '/payments/promo-codes/',
            create: '/payments/promo-codes/',
            detail: (id: string) => `/payments/promo-codes/${id}/`,
            validate: '/payments/promo-codes/validate/',
        },
    },
    core: {
        settings: '/core/settings/',
        announcements: '/core/announcements/',
        announcementDetail: (id: string) => `/core/announcements/${id}/`,
        newsTicker: '/core/news-ticker/',
        newsTickerDetail: (id: string) => `/core/news-ticker/${id}/`,
        albumPhotos: '/core/album-photos/',
        albumPhotoDetail: (id: string) => `/core/album-photos/${id}/`,
        albumBatchUpload: '/core/album-photos/batch-upload/',
        albumReorder: '/core/album-photos/reorder/',
        specialOffers: '/core/special-offers/',
        specialOfferDetail: (id: string) => `/core/special-offers/${id}/`,
        specialOfferAction: (id: string, action: 'publish' | 'unpublish' | 'activate' | 'deactivate') =>
            `/core/special-offers/${id}/${action}/`,
    },
    careers: {
        jobs: '/careers/jobs/',
        jobDetail: (id: string) => `/careers/jobs/${id}/`,
        applications: '/careers/applications/',
        applicationDetail: (id: string) => `/careers/applications/${id}/`,
        updateStatus: (id: string) => `/careers/applications/${id}/update_status/`,
    },
    quizzes: {
        list: (courseId: string) => `/courses/courses/${courseId}/quizzes/`,
        create: (courseId: string) => `/courses/courses/${courseId}/quizzes/`,
        detail: (courseId: string, quizId: string) =>
            `/courses/courses/${courseId}/quizzes/${quizId}/`,
        update: (courseId: string, quizId: string) =>
            `/courses/courses/${courseId}/quizzes/${quizId}/`,
        delete: (courseId: string, quizId: string) =>
            `/courses/courses/${courseId}/quizzes/${quizId}/`,
        start: (courseId: string, quizId: string) =>
            `/courses/courses/${courseId}/quizzes/${quizId}/start/`,
        submit: (courseId: string, quizId: string) =>
            `/courses/courses/${courseId}/quizzes/${quizId}/submit/`,
        mySubmissions: '/courses/my-quiz-submissions/',
        lookup: (quizId: string) => `/courses/quizzes/${quizId}/`,
        logWarning: '/courses/quizzes/log-warning/',
        undisqualify: (submissionId: string) => `/courses/submissions/${submissionId}/undisqualify/`,
        deleteSubmission: (submissionId: string) => `/courses/submissions/${submissionId}/`,
        answerSheet: (submissionId: string) => `/courses/submissions/${submissionId}/answer-sheet/`,
        questionSheet: (quizId: string) => `/courses/quizzes/${quizId}/question-sheet/`,
    },
    quizQuestions: {
        list: (courseId: string, quizId: string) =>
            `/courses/courses/${courseId}/quizzes/${quizId}/questions/`,
        create: (courseId: string, quizId: string) =>
            `/courses/courses/${courseId}/quizzes/${quizId}/questions/`,
        detail: (courseId: string, quizId: string, questionId: string) =>
            `/courses/courses/${courseId}/quizzes/${quizId}/questions/${questionId}/`,
        update: (courseId: string, quizId: string, questionId: string) =>
            `/courses/courses/${courseId}/quizzes/${quizId}/questions/${questionId}/`,
        delete: (courseId: string, quizId: string, questionId: string) =>
            `/courses/courses/${courseId}/quizzes/${quizId}/questions/${questionId}/`,
        validateBulk: (courseId: string, quizId: string) =>
            `/courses/courses/${courseId}/quizzes/${quizId}/questions/validate-bulk/`,
        bulkImport: (courseId: string, quizId: string) =>
            `/courses/courses/${courseId}/quizzes/${quizId}/questions/bulk-import/`,
    },
    courseMaterials: {
        list: (courseId: string) => `/courses/courses/${courseId}/materials/`,
        create: (courseId: string) => `/courses/courses/${courseId}/materials/`,
        detail: (courseId: string, materialId: string) =>
            `/courses/courses/${courseId}/materials/${materialId}/`,
        delete: (courseId: string, materialId: string) =>
            `/courses/courses/${courseId}/materials/${materialId}/`,
        deleteBulk: (courseId: string) => `/courses/courses/${courseId}/materials/bulk-delete/`,
    },
};

// Career API Calls
export const getJobs = (params?: Record<string, any>): Promise<AxiosResponse<PaginatedResponse<Job[]>>> =>
    api.get<PaginatedResponse<Job[]>>(endpoints.careers.jobs, { params });

export const getJobDetail = (id: string): Promise<AxiosResponse<Job>> =>
    api.get<Job>(endpoints.careers.jobDetail(id));

export const createJob = (data: JobCreateUpdateData): Promise<AxiosResponse<Job>> =>
    api.post<Job>(endpoints.careers.jobs, data);

export const updateJob = (id: string, data: Partial<JobCreateUpdateData>): Promise<AxiosResponse<Job>> =>
    api.put<Job>(endpoints.careers.jobDetail(id), data);

export const deleteJob = (id: string): Promise<AxiosResponse<void>> =>
    api.delete<void>(endpoints.careers.jobDetail(id));

export const applyForJob = (data: FormData): Promise<AxiosResponse<JobApplication>> =>
    api.post<JobApplication>(endpoints.careers.applications, data);

export const getApplications = (params?: Record<string, any>): Promise<AxiosResponse<PaginatedResponse<JobApplication[]>>> =>
    api.get<PaginatedResponse<JobApplication[]>>(endpoints.careers.applications, { params });

export const updateApplicationStatus = (id: string, status: JobApplicationStatus): Promise<AxiosResponse<any>> =>
    api.patch(endpoints.careers.updateStatus(id), { status });


// Site Settings API Calls
export const getSiteSettings = (): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.get<ApiResponse<any>>(endpoints.core.settings);

export const updateSiteSettings = (data: FormData | any): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.patch<ApiResponse<any>>(endpoints.core.settings, data);

// Album Photos API Calls
export const getAlbumPhotos = (): Promise<AxiosResponse<ApiResponse<AlbumPhoto[]>>> =>
    api.get<ApiResponse<AlbumPhoto[]>>(endpoints.core.albumPhotos);

export const createAlbumPhoto = (data: FormData): Promise<AxiosResponse<ApiResponse<AlbumPhoto>>> =>
    api.post<ApiResponse<AlbumPhoto>>(endpoints.core.albumPhotos, data);

export const batchUploadAlbumPhotos = (data: FormData): Promise<AxiosResponse<ApiResponse<AlbumPhoto[]>>> =>
    api.post<ApiResponse<AlbumPhoto[]>>(endpoints.core.albumBatchUpload, data);

export const updateAlbumPhoto = (id: string, data: FormData | Partial<AlbumPhoto>): Promise<AxiosResponse<ApiResponse<AlbumPhoto>>> =>
    api.patch<ApiResponse<AlbumPhoto>>(endpoints.core.albumPhotoDetail(id), data);

export const deleteAlbumPhoto = (id: string): Promise<AxiosResponse<ApiResponse<void>>> =>
    api.delete<ApiResponse<void>>(endpoints.core.albumPhotoDetail(id));

export const reorderAlbumPhotos = (orders: { id: string; order: number }[]): Promise<AxiosResponse<ApiResponse<void>>> =>
    api.post<ApiResponse<void>>(endpoints.core.albumReorder, { orders });


// Special Offers API Calls
export const getSpecialOffers = (includeAll = false): Promise<AxiosResponse<ApiResponse<SpecialOffer[]>>> =>
    api.get<ApiResponse<SpecialOffer[]>>(endpoints.core.specialOffers, {
        params: includeAll ? { include_all: "true" } : undefined,
    });

export const createSpecialOffer = (data: FormData): Promise<AxiosResponse<ApiResponse<SpecialOffer>>> =>
    api.post<ApiResponse<SpecialOffer>>(endpoints.core.specialOffers, data);

export const updateSpecialOffer = (id: string, data: FormData): Promise<AxiosResponse<ApiResponse<SpecialOffer>>> =>
    api.patch<ApiResponse<SpecialOffer>>(endpoints.core.specialOfferDetail(id), data);

export const deleteSpecialOffer = (id: string): Promise<AxiosResponse<ApiResponse<void>>> =>
    api.delete<ApiResponse<void>>(endpoints.core.specialOfferDetail(id));

export const updateSpecialOfferStatus = (
    id: string,
    action: 'publish' | 'unpublish' | 'activate' | 'deactivate',
): Promise<AxiosResponse<ApiResponse<SpecialOffer>>> =>
    api.post<ApiResponse<SpecialOffer>>(endpoints.core.specialOfferAction(id, action));

// Payment API Calls
export const getPayments = <T = ApiResponse<Payment[]>>(
    params?: Record<string, any>,
    pageUrl?: string | null,
): Promise<AxiosResponse<T>> => {
    if (pageUrl) {
        return api.get<T>(pageUrl);
    }
    return api.get<T>(endpoints.payments.list, { params });
};

export const createPaymentOrder = (data: PaymentCreateData): Promise<AxiosResponse<ApiResponse<Payment>>> =>
    api.post<ApiResponse<Payment>>(endpoints.payments.create, data);

export const getPaymentDetail = (id: string): Promise<AxiosResponse<ApiResponse<Payment>>> =>
    api.get<ApiResponse<Payment>>(endpoints.payments.detail(id));

export const approvePayment = (id: string): Promise<AxiosResponse<ApiResponse<Payment>>> =>
    api.post<ApiResponse<Payment>>(endpoints.payments.approve(id));

export const rejectPayment = (id: string, feedback?: string): Promise<AxiosResponse<ApiResponse<Payment>>> =>
    api.post<ApiResponse<Payment>>(endpoints.payments.reject(id), { feedback });


// Instructor Request API Calls
export const createInstructorRequest = (data: CreateInstructorRequest) =>
    api.post(endpoints.instructorRequests.create, data);

export const getInstructorRequests = <T = any>(
    params?: Record<string, string>,
    pageUrl?: string | null
): Promise<AxiosResponse<T>> => {
    if (pageUrl) {
        return api.get<T>(pageUrl);
    }
    return api.get<T>(endpoints.instructorRequests.list, { params });
};

export const getInstructorRequestDetail = <T = any>(id: string): Promise<AxiosResponse<T>> =>
    api.get<T>(endpoints.instructorRequests.detail(id));

export const reviewInstructorRequest = (
    id: string,
    data: { status: 'APPROVED' | 'REJECTED'; feedback?: string }
): Promise<AxiosResponse> =>
    api.post(endpoints.instructorRequests.review(id), data);


// User Management API Calls
export const updateUserRole = (userId: string, role: string) =>
    api.patch(endpoints.users.updateRole(userId), { role });

export const getUserDetail = (userId: string) =>
    api.get(endpoints.users.detail(userId));



// Category API Calls
export const getCategories = <T = CategoryListResponse>(
    params?: Record<string, any>,
    pageUrl?: string | null,
    signal?: AbortSignal,
): Promise<AxiosResponse<T>> => {
    if (pageUrl) {
        return api.get<T>(pageUrl, { signal });
    }
    return api.get<T>(endpoints.categories.list, { params, signal });
};

export const getCategoryDetail = (id: string): Promise<AxiosResponse<CategoryDetailResponse>> =>
    api.get<CategoryDetailResponse>(endpoints.categories.detail(id));

export const createCategory = (data: Partial<Category>): Promise<AxiosResponse<ApiResponse<Category>>> =>
    api.post<ApiResponse<Category>>(endpoints.categories.create, data);

export const updateCategory = (id: string, data: Partial<Category>): Promise<AxiosResponse<ApiResponse<Category>>> =>
    api.put<ApiResponse<Category>>(endpoints.categories.update(id), data);

export const deleteCategory = (id: string): Promise<AxiosResponse<void>> =>
    api.delete<void>(endpoints.categories.delete(id));


// Course API Calls
export const getCourses = <T = CourseListResponse>(
    params?: Record<string, any>,
    pageUrl?: string | null,
    signal?: AbortSignal,
): Promise<AxiosResponse<T>> => {
    if (pageUrl) {
        return api.get<T>(pageUrl, { signal });
    }
    return api.get<T>(endpoints.courses.list, { params, signal });
};

export const getCourseDetail = (id: string): Promise<AxiosResponse<CourseDetailResponse>> =>
    api.get<CourseDetailResponse>(endpoints.courses.detail(id));

export const createCourse = (
    data: FormData
): Promise<AxiosResponse<ApiResponse<CourseDetail>>> =>
    api.post<ApiResponse<CourseDetail>>(endpoints.courses.create, data);

export const updateCourse = (id: string, data: FormData): Promise<AxiosResponse<ApiResponse<CourseDetail>>> =>
    api.put<ApiResponse<CourseDetail>>(endpoints.courses.update(id), data);

export const deleteCourse = (id: string): Promise<AxiosResponse<void>> =>
    api.delete<void>(endpoints.courses.delete(id));

export const submitCourseForReview = (id: string): Promise<AxiosResponse<void>> =>
    api.post<void>(endpoints.courses.submit(id));

export const reviewCourse = (id: string, data: { status: 'APPROVED' | 'REJECTED' | 'PUBLISHED' | 'DRAFT'; feedback?: string }): Promise<AxiosResponse<ApiResponse<CourseDetail>>> =>
    api.post<ApiResponse<CourseDetail>>(endpoints.courses.review(id), data);

export const publishCourse = (id: string): Promise<AxiosResponse<ApiResponse<CourseDetail>>> =>
    api.post<ApiResponse<CourseDetail>>(endpoints.courses.publish(id));

export const unpublishCourse = (id: string): Promise<AxiosResponse<ApiResponse<CourseDetail>>> =>
    api.post<ApiResponse<CourseDetail>>(endpoints.courses.unpublish(id));

export const getFeaturedCourses = (): Promise<AxiosResponse<ApiResponse<CoursesSummary[]>>> =>
    api.get<ApiResponse<CoursesSummary[]>>(endpoints.courses.featured);

export const setCourseFeatured = (
    id: string,
    isFeatured: boolean,
): Promise<AxiosResponse<ApiResponse<CoursesSummary>>> =>
    api.post<ApiResponse<CoursesSummary>>(endpoints.courses.featuredStatus(id), {
        is_featured: isFeatured,
    });

export const updateFeaturedCourseOrder = (
    courseIds: string[],
): Promise<AxiosResponse<ApiResponse<CoursesSummary[]>>> =>
    api.put<ApiResponse<CoursesSummary[]>>(endpoints.courses.featured, {
        course_ids: courseIds,
    });


export const getMyCourses = <T = CourseListResponse>(
    params?: Record<string, any>,
    pageUrl?: string | null,
): Promise<AxiosResponse<T>> => {
    if (pageUrl) {
        return api.get<T>(pageUrl);
    }
    return api.get<T>(endpoints.courses.myCourses, { params });
};


// Section API Calls
export const getSections = <T = ApiResponse<Section[]>>(
    courseId: string,
    params?: Record<string, any>,
    pageUrl?: string | null,
): Promise<AxiosResponse<T>> => {
    if (pageUrl) {
        return api.get<T>(pageUrl);
    }
    return api.get<T>(endpoints.sections.list(courseId), { params });
};

export const getSectionDetail = (courseId: string, sectionId: string): Promise<AxiosResponse<ApiResponse<Section>>> =>
    api.get<ApiResponse<Section>>(endpoints.sections.detail(courseId, sectionId));

export const createSection = (courseId: string, data: SectionCreateData): Promise<AxiosResponse<ApiResponse<Section>>> =>
    api.post<ApiResponse<Section>>(endpoints.sections.create(courseId), data);

export const updateSection = (courseId: string, sectionId: string, data: Partial<SectionCreateData>): Promise<AxiosResponse<ApiResponse<Section>>> =>
    api.put<ApiResponse<Section>>(endpoints.sections.update(courseId, sectionId), data);

export const deleteSection = (courseId: string, sectionId: string): Promise<AxiosResponse<void>> =>
    api.delete<void>(endpoints.sections.delete(courseId, sectionId));


// Lesson API Calls
export const getLessons = <T = ApiResponse<Lesson[]>>(
    courseId: string,
    sectionId: string,
    params?: Record<string, any>,
    pageUrl?: string | null,
): Promise<AxiosResponse<T>> => {
    if (pageUrl) {
        return api.get<T>(pageUrl);
    }
    return api.get<T>(endpoints.lessons.list(courseId, sectionId), { params });
};

export const getLessonDetail = (courseId: string, sectionId: string, lessonId: string): Promise<AxiosResponse<ApiResponse<Lesson>>> =>
    api.get<ApiResponse<Lesson>>(endpoints.lessons.detail(courseId, sectionId, lessonId));

const toLessonFormData = (
    data: LessonCreateUpdateData | Partial<LessonCreateUpdateData>,
): FormData => {
    const formData = new FormData();
    Object.entries(data).forEach(([key, value]) => {
        if (value !== undefined && value !== null) {
            formData.append(key, value instanceof File ? value : String(value));
        }
    });
    return formData;
};

const containsFile = (data: LessonCreateUpdateData | Partial<LessonCreateUpdateData>) =>
    typeof File !== 'undefined' &&
    Object.values(data).some((value) => value instanceof File);

export const createLesson = (courseId: string, sectionId: string, data: LessonCreateUpdateData): Promise<AxiosResponse<ApiResponse<Lesson>>> =>
    api.post<ApiResponse<Lesson>>(
        endpoints.lessons.create(courseId, sectionId),
        containsFile(data) ? toLessonFormData(data) : data,
    );

export const updateLesson = (
    courseId: string,
    sectionId: string,
    lessonId: string,
    data: Partial<LessonCreateUpdateData>
): Promise<AxiosResponse<ApiResponse<Lesson>>> =>
    api.put<ApiResponse<Lesson>>(
        endpoints.lessons.update(courseId, sectionId, lessonId),
        containsFile(data) ? toLessonFormData(data) : data,
    );

export const getLessonAudio = (
    courseId: string,
    sectionId: string,
    lessonId: string,
): Promise<AxiosResponse<Blob>> =>
    api.get<Blob>(endpoints.lessons.audio(courseId, sectionId, lessonId), {
        responseType: 'blob',
    });


export const deleteLesson = (courseId: string, sectionId: string, lessonId: string): Promise<AxiosResponse<void>> =>
    api.delete<void>(endpoints.lessons.delete(courseId, sectionId, lessonId));

export const toggleLessonCompletion = (courseId: string, sectionId: string, lessonId: string): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.post<ApiResponse<any>>(endpoints.lessons.toggleComplete(courseId, sectionId, lessonId));


// Review API Calls
export const getReviews = <T = ApiResponse<Review[]>>(
    courseId: string,
    params?: Record<string, any>,
    pageUrl?: string | null,
): Promise<AxiosResponse<T>> => {
    if (pageUrl) {
        return api.get<T>(pageUrl);
    }
    return api.get<T>(endpoints.reviews.list(courseId), { params });
};

export const getReviewDetail = (courseId: string, reviewId: string): Promise<AxiosResponse<ApiResponse<Review>>> =>
    api.get<ApiResponse<Review>>(endpoints.reviews.detail(courseId, reviewId));

export const createReview = (courseId: string, data: ReviewCreateUpdateData): Promise<AxiosResponse<ApiResponse<Review>>> =>
    api.post<ApiResponse<Review>>(endpoints.reviews.create(courseId), data);

export const updateReview = (courseId: string, reviewId: string, data: ReviewCreateUpdateData): Promise<AxiosResponse<ApiResponse<Review>>> =>
    api.put<ApiResponse<Review>>(endpoints.reviews.update(courseId, reviewId), data);

export const deleteReview = (courseId: string, reviewId: string): Promise<AxiosResponse<void>> =>
    api.delete<void>(endpoints.reviews.delete(courseId, reviewId));


// My Profile API Calls
export const getMyProfile = (): Promise<AxiosResponse<ApiResponse<User>>> =>
    api.get<ApiResponse<User>>(endpoints.profile.get);

export const updateMyProfile = (data: Partial<User> | FormData): Promise<AxiosResponse<ApiResponse<User>>> =>
    api.put<ApiResponse<User>>(endpoints.profile.update, data);


// Enrollment API Calls
export const enrollInCourse = (courseId: string): Promise<AxiosResponse<ApiResponse<Enrollment>>> =>
    api.post<ApiResponse<Enrollment>>(endpoints.enrollments.enroll, { course: courseId });

export const getEnrollments = <T = PaginatedResponse<Enrollment[]>>(
    params?: Record<string, any>,
    pageUrl?: string | null,
): Promise<AxiosResponse<T>> => {
    if (pageUrl) {
        return api.get<T>(pageUrl);
    }
    return api.get<T>(endpoints.enrollments.list, { params });
};

// Announcement API Calls
export const getAnnouncements = <T = ApiResponse<any[]>>(
    params?: Record<string, any>,
    pageUrl?: string | null,
): Promise<AxiosResponse<T>> => {
    if (pageUrl) {
        return api.get<T>(pageUrl);
    }
    return api.get<T>(endpoints.core.announcements, { params });
};

export const getAnnouncementDetail = (id: string): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.get<ApiResponse<any>>(endpoints.core.announcementDetail(id));

export const createAnnouncement = (data: any): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.post<ApiResponse<any>>(endpoints.core.announcements, data);

export const updateAnnouncement = (id: string, data: any): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.put<ApiResponse<any>>(endpoints.core.announcementDetail(id), data);

export const deleteAnnouncement = (id: string): Promise<AxiosResponse<void>> =>
    api.delete<void>(endpoints.core.announcementDetail(id));

export const getCourseAnnouncements = <T = ApiResponse<any[]>>(
    params?: Record<string, any>,
    pageUrl?: string | null,
): Promise<AxiosResponse<T>> => {
    if (pageUrl) {
        return api.get<T>(pageUrl);
    }
    return api.get<T>(endpoints.courses.listAnnouncements, { params });
};

export const getCourseAnnouncementsByCourse = <T = ApiResponse<any[]>>(courseId: string): Promise<AxiosResponse<T>> =>
    api.get<T>(endpoints.courses.announcements(courseId));

export const getCourseAnnouncementDetail = (id: string): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.get<ApiResponse<any>>(endpoints.courses.announcementDetail(id));

export const createCourseAnnouncement = (
    courseId: string,
    data: any,
): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.post<ApiResponse<any>>(endpoints.courses.announcements(courseId), data);

export const updateCourseAnnouncement = (
    id: string,
    data: any,
): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.put<ApiResponse<any>>(endpoints.courses.announcementDetail(id), data);

export const deleteCourseAnnouncement = (id: string): Promise<AxiosResponse<void>> =>
    api.delete<void>(endpoints.courses.announcementDetail(id));


// News Ticker API Calls
export const getNewsTickerItems = <T = ApiResponse<any[]>>(
    params?: Record<string, any>,
    pageUrl?: string | null,
): Promise<AxiosResponse<T>> => {
    if (pageUrl) {
        return api.get<T>(pageUrl);
    }
    return api.get<T>(endpoints.core.newsTicker, { params });
};

export const getNewsTickerItemDetail = (id: string): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.get<ApiResponse<any>>(endpoints.core.newsTickerDetail(id));

export const createNewsTickerItem = (data: any): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.post<ApiResponse<any>>(endpoints.core.newsTicker, data);

export const updateNewsTickerItem = (id: string, data: any): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.put<ApiResponse<any>>(endpoints.core.newsTickerDetail(id), data);

export const deleteNewsTickerItem = (id: string): Promise<AxiosResponse<void>> =>
    api.delete<void>(endpoints.core.newsTickerDetail(id));


// Password Reset API Calls
export const requestPasswordReset = (data: PasswordResetRequestData): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.post<ApiResponse<any>>(endpoints.auth.passwordReset, data);

export const confirmPasswordReset = (data: PasswordResetConfirmData): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.post<ApiResponse<any>>(endpoints.auth.passwordResetConfirm, data);


// Quiz API Calls
export const getQuizzes = (courseId: string): Promise<AxiosResponse<ApiResponse<Quiz[]>>> =>
    api.get<ApiResponse<Quiz[]>>(endpoints.quizzes.list(courseId));

export const getQuizDetail = (courseId: string, quizId: string): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.get<ApiResponse<any>>(endpoints.quizzes.detail(courseId, quizId));

export const getQuizSubmissionsForInstructor = (courseId: string, quizId: string): Promise<AxiosResponse<ApiResponse<any[]>>> =>
    api.get<ApiResponse<any[]>>(`${endpoints.quizzes.detail(courseId, quizId)}submissions/`);

export const createQuiz = (courseId: string, data: { title: string; duration_minutes: number; pin_code: string }): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.post<ApiResponse<any>>(endpoints.quizzes.list(courseId), data);

export const updateQuiz = (courseId: string, quizId: string, data: Partial<Quiz>): Promise<AxiosResponse<ApiResponse<Quiz>>> =>
    api.patch<ApiResponse<Quiz>>(endpoints.quizzes.detail(courseId, quizId), data);

export const deleteQuiz = (courseId: string, quizId: string): Promise<AxiosResponse<ApiResponse<void>>> =>
    api.delete<ApiResponse<void>>(endpoints.quizzes.detail(courseId, quizId));

export const startQuiz = (courseId: string, quizId: string, data: { pin_code: string }): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.post<ApiResponse<any>>(endpoints.quizzes.start(courseId, quizId), data);

export const submitQuiz = (courseId: string, quizId: string, data: { answers: any[]; warnings_count: number }): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.post<ApiResponse<any>>(endpoints.quizzes.submit(courseId, quizId), data);

export const getMyQuizSubmissions = (): Promise<AxiosResponse<ApiResponse<any[]>>> =>
    api.get<ApiResponse<any[]>>(endpoints.quizzes.mySubmissions);

export const lookupQuiz = (quizId: string): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.get<ApiResponse<any>>(endpoints.quizzes.lookup(quizId));

export const logWarning = (submissionId: string): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.post<ApiResponse<any>>(endpoints.quizzes.logWarning, { submission_id: submissionId });

export const undisqualifyStudent = (submissionId: string): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.post<ApiResponse<any>>(endpoints.quizzes.undisqualify(submissionId));

export const deleteQuizSubmission = (submissionId: string): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.delete<ApiResponse<any>>(endpoints.quizzes.deleteSubmission(submissionId));

export const getAnswerSheet = (submissionId: string): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.get<ApiResponse<any>>(endpoints.quizzes.answerSheet(submissionId));

export const getQuestionSheet = (quizId: string): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.get<ApiResponse<any>>(endpoints.quizzes.questionSheet(quizId));


// Quiz Question API Calls
export const getQuizQuestions = (courseId: string, quizId: string): Promise<AxiosResponse<ApiResponse<any[]>>> =>
    api.get<ApiResponse<any[]>>(endpoints.quizQuestions.list(courseId, quizId));

export const createQuizQuestion = (courseId: string, quizId: string, data: any): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.post<ApiResponse<any>>(endpoints.quizQuestions.list(courseId, quizId), data);

export const updateQuizQuestion = (courseId: string, quizId: string, questionId: string, data: any): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.put<ApiResponse<any>>(endpoints.quizQuestions.detail(courseId, quizId, questionId), data);

export const deleteQuizQuestion = (courseId: string, quizId: string, questionId: string): Promise<AxiosResponse<ApiResponse<void>>> =>
    api.delete<ApiResponse<void>>(endpoints.quizQuestions.detail(courseId, quizId, questionId));

export const validateBulkQuizQuestions = (
    courseId: string,
    quizId: string,
    file: File
): Promise<AxiosResponse<any>> => {
    const formData = new FormData();
    formData.append('file', file);
    return api.post<any>(endpoints.quizQuestions.validateBulk(courseId, quizId), formData, {
        headers: {
            'Content-Type': 'multipart/form-data',
        },
    });
};

export const bulkImportQuizQuestions = (
    courseId: string,
    quizId: string,
    payload: { questions: any[] } | FormData
): Promise<AxiosResponse<ApiResponse<any>>> => {
    if (payload instanceof FormData) {
        return api.post<ApiResponse<any>>(endpoints.quizQuestions.bulkImport(courseId, quizId), payload, {
            headers: {
                'Content-Type': 'multipart/form-data',
            },
        });
    }
    return api.post<ApiResponse<any>>(endpoints.quizQuestions.bulkImport(courseId, quizId), payload);
};

// Course Materials API Calls
export const getCourseMaterials = (courseId: string): Promise<AxiosResponse<ApiResponse<CourseMaterial[]>>> =>
    api.get<ApiResponse<CourseMaterial[]>>(endpoints.courseMaterials.list(courseId));

export const uploadCourseMaterial = (
    courseId: string,
    formData: FormData,
    onUploadProgress?: (progressEvent: any) => void
): Promise<AxiosResponse<ApiResponse<CourseMaterial>>> =>
    api.post<ApiResponse<CourseMaterial>>(endpoints.courseMaterials.create(courseId), formData, {
        headers: {
            'Content-Type': 'multipart/form-data',
        },
        onUploadProgress,
    });

export const deleteCourseMaterial = (courseId: string, materialId: string): Promise<AxiosResponse<ApiResponse<void>>> =>
    api.delete<ApiResponse<void>>(endpoints.courseMaterials.detail(courseId, materialId));

export const deleteCourseMaterialsBulk = (courseId: string, materialIds: string[]): Promise<AxiosResponse<ApiResponse<void>>> =>
    api.post<ApiResponse<void>>(endpoints.courseMaterials.deleteBulk(courseId), { ids: materialIds });

// Promo Code API Calls
export const getPromoCodes = <T = ApiResponse<PromoCode[]>>(
    params?: Record<string, any>,
): Promise<AxiosResponse<T>> => api.get<T>(endpoints.payments.promoCodes.list, { params });

export const createPromoCode = (data: Partial<PromoCode>): Promise<AxiosResponse<ApiResponse<PromoCode>>> =>
    api.post<ApiResponse<PromoCode>>(endpoints.payments.promoCodes.create, data);

export const updatePromoCode = (id: string, data: Partial<PromoCode>): Promise<AxiosResponse<ApiResponse<PromoCode>>> =>
    api.put<ApiResponse<PromoCode>>(endpoints.payments.promoCodes.detail(id), data);

export const deletePromoCode = (id: string): Promise<AxiosResponse<void>> =>
    api.delete<void>(endpoints.payments.promoCodes.detail(id));

export const validatePromoCode = (code: string, courseId: string): Promise<AxiosResponse<PromoCodeValidateResponse>> =>
    api.post<PromoCodeValidateResponse>(endpoints.payments.promoCodes.validate, { code, course_id: courseId });

// Admin User Full Detail & Operations API Calls
export const getUserFullDetail = (userId: string): Promise<AxiosResponse<ApiResponse<AdminUserFullDetail>>> =>
    api.get<ApiResponse<AdminUserFullDetail>>(`/accounts/users/${userId}/full_detail/`);

export const adminUpdateUser = (userId: string, data: Partial<User>): Promise<AxiosResponse<ApiResponse<User>>> =>
    api.patch<ApiResponse<User>>(`/accounts/users/${userId}/`, data);

export const adminManualEnroll = (userId: string, courseId: string): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.post<ApiResponse<any>>(`/accounts/users/${userId}/manual_enroll/`, { course_id: courseId });

export const adminUnenroll = (userId: string, courseId: string): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.post<ApiResponse<any>>(`/accounts/users/${userId}/unenroll/`, { course_id: courseId });

export const adminToggleVerification = (userId: string, fieldType: 'email' | 'phone', status?: boolean): Promise<AxiosResponse<ApiResponse<User>>> =>
    api.post<ApiResponse<User>>(`/accounts/users/${userId}/toggle_verification/`, { type: fieldType, status });

export const adminSendPasswordReset = (userId: string): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.post<ApiResponse<any>>(`/accounts/users/${userId}/send_password_reset/`);

export const adminSendVerification = (userId: string): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.post<ApiResponse<any>>(`/accounts/users/${userId}/send_verification/`);

// ==========================================
// Certificate Management & Verification APIs
// ==========================================
export const getCourseCertificateConfig = (courseId: string): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.get<ApiResponse<any>>(`/enrollments/certificate-configs/course/${courseId}/`);

export const saveCourseCertificateConfig = (courseId: string, data: FormData | Record<string, any>): Promise<AxiosResponse<ApiResponse<any>>> => {
    const isFormData = data instanceof FormData;
    return api.post<ApiResponse<any>>(`/enrollments/certificate-configs/course/${courseId}/`, data, {
        headers: isFormData ? { 'Content-Type': 'multipart/form-data' } : undefined,
    });
};

export const getCourseCertificateCandidates = (courseId: string): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.get<ApiResponse<any>>(`/enrollments/certificates/candidates/${courseId}/`);

export const manualIssueCertificate = (enrollmentId: string, studentName?: string): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.post<ApiResponse<any>>('/enrollments/certificates/manual_issue/', { enrollment_id: enrollmentId, student_name: studentName });

export const adminUpdateCertificate = (certificateId: string, data: Record<string, any>): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.patch<ApiResponse<any>>(`/enrollments/certificates/${certificateId}/`, data);

export const getMyCertificates = (): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.get<ApiResponse<any>>('/enrollments/certificates/my_certificates/');

export const verifyCertificate = (certificateNumber: string): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.get<ApiResponse<any>>(`/enrollments/certificates/verify/${encodeURIComponent(certificateNumber)}/`);

// ==========================================
// Course Coordinators Management APIs
// ==========================================
export const getCourseCoordinators = (courseId: string): Promise<AxiosResponse<ApiResponse<User[]>>> =>
    api.get<ApiResponse<User[]>>(`/courses/courses/${courseId}/coordinators/`);

export const addCourseCoordinator = (courseId: string, instructorId: string): Promise<AxiosResponse<ApiResponse<User>>> =>
    api.post<ApiResponse<User>>(`/courses/courses/${courseId}/coordinators/`, { instructor_id: instructorId });

export const removeCourseCoordinator = (courseId: string, instructorId: string): Promise<AxiosResponse<ApiResponse<any>>> =>
    api.post<ApiResponse<any>>(`/courses/courses/${courseId}/remove-coordinator/`, { instructor_id: instructorId });

export const getAvailableInstructors = (courseId: string, search?: string): Promise<AxiosResponse<ApiResponse<User[]>>> =>
    api.get<ApiResponse<User[]>>(`/courses/courses/${courseId}/available-instructors/`, {
        params: search ? { search } : undefined,
    });
