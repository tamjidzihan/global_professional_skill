import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, Link } from 'react-router-dom';
import {
    CreditCard,
    ShieldCheck,
    ChevronLeft,
    CheckCircle2,
    AlertCircle,
    BookOpen,
    QrCode,
    Phone,
    Hash,
    Info,
    Tag
} from 'lucide-react';
import { useCourses } from '../../hooks/useCourses';
import { usePayments } from '../../hooks/usePayments';
import { useAuth } from '../../hooks/useAuth';
import Breadcrumb from '../components/Breadcrumb';
import { toast } from 'react-hot-toast';
import { getSiteSettings, validatePromoCode } from '../../lib/api';
import { getApiErrorMessage } from '../../lib/errorUtils';
import type { PaymentCreateData, SiteSettings } from '../../types';
import bkashLogo from '../../assets/payment/bkash-logo.png';
import banglaQrLogo from '../../assets/payment/bangla-qr-logo.png';

const CheckoutPage: React.FC = () => {
    const { id } = useParams<{ id: string }>();
    const navigate = useNavigate();
    const { user } = useAuth();
    const { course, fetchCourseDetail, loading: courseLoading, error: courseError } = useCourses();
    const { initiatePayment, loading: paymentLoading } = usePayments();

    const [paymentMethod, setPaymentMethod] = useState<'BKASH' | 'BANGLA_QR'>('BKASH');
    const [transactionId, setTransactionId] = useState('');
    const [senderNumber, setSenderNumber] = useState('');
    const [isSuccess, setIsSuccess] = useState(false);
    const [isPromoEnrollment, setIsPromoEnrollment] = useState(false);
    const [siteSettings, setSiteSettings] = useState<SiteSettings | null>(null);

    // Promo Code state
    const [promoInput, setPromoInput] = useState('');
    const [validatingPromo, setValidatingPromo] = useState(false);
    const [appliedPromo, setAppliedPromo] = useState<{
        code: string;
        discount_percentage: number;
        original_price: number;
        discount_amount: number;
        final_price: number;
    } | null>(null);

    useEffect(() => {
        if (id) {
            fetchCourseDetail(id);
        }
    }, [id, fetchCourseDetail]);

    useEffect(() => {
        const loadSettings = async () => {
            try {
                const response = await getSiteSettings();
                if (response.data.success) {
                    setSiteSettings(response.data.data);
                }
            } catch (error) {
                console.error('Failed to fetch site settings', error);
            }
        };
        loadSettings();
    }, []);

    // If already enrolled, redirect to course detail
    useEffect(() => {
        if (course?.is_enrolled && course.slug) {
            navigate(`/courses/${course.slug}`);
        }
    }, [course, navigate]);

    const handleApplyPromoCode = async () => {
        if (!promoInput.trim() || !course) return;
        setValidatingPromo(true);
        try {
            const res = await validatePromoCode(promoInput.trim(), course.id);
            if (res.data.success) {
                setAppliedPromo(res.data.data);
                toast.success(res.data.message || 'Promo code applied successfully!');
            }
        } catch (error: unknown) {
            toast.error(getApiErrorMessage(error, 'Invalid or expired promo code.'));
            setAppliedPromo(null);
        } finally {
            setValidatingPromo(false);
        }
    };

    const handleRemovePromo = () => {
        setAppliedPromo(null);
        setPromoInput('');
        toast.success('Promo code removed.');
    };

    const handlePayment = async (e: React.FormEvent) => {
        e.preventDefault();

        if (!course || !user) return;

        const isFullyDiscounted = Boolean(appliedPromo && appliedPromo.final_price <= 0);
        if (!isFullyDiscounted && (!transactionId.trim() || (paymentMethod === 'BKASH' && !senderNumber.trim()))) {
            toast.error(paymentMethod === 'BKASH'
                ? 'Please provide your Transaction ID and bKash sender number.'
                : 'Please provide your transaction or reference ID.');
            return;
        }

        const finalAmount = appliedPromo ? appliedPromo.final_price : course.price;

        const paymentData: PaymentCreateData = {
            course: course.id,
            amount: finalAmount,
            currency: 'BDT',
            payment_method: paymentMethod,
            promo_code: appliedPromo ? appliedPromo.code : undefined,
            metadata: {
                student_name: user.full_name || user.email,
                course_title: course.title,
                ...(appliedPromo ? {
                    promo_code: appliedPromo.code,
                    discount_percentage: appliedPromo.discount_percentage,
                    discount_amount: appliedPromo.discount_amount,
                    original_price: appliedPromo.original_price,
                } : {})
            }
        };
        if (!isFullyDiscounted) {
            paymentData.transaction_id = transactionId.trim();
            if (senderNumber.trim()) {
                paymentData.sender_number = senderNumber.trim();
            }
        }

        const result = await initiatePayment(paymentData);
        if (result) {
            setIsPromoEnrollment(result.status === 'COMPLETED');
            setIsSuccess(true);
        }
    };

    if (courseLoading || (!course && !courseError)) {
        return (
            <div className="min-h-screen flex items-center justify-center bg-gray-50">
                <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-[#0066CC]"></div>
            </div>
        );
    }

    if (!course) {
        return (
            <div className="min-h-screen flex items-center justify-center bg-gray-50 p-4">
                <div className="text-center bg-white p-8 rounded-xl shadow-sm border border-gray-100 max-w-md w-full">
                    <AlertCircle className="w-16 h-16 text-red-500 mx-auto mb-4" />
                    <h2 className="text-2xl font-bold text-gray-800 mb-2">Course Not Found</h2>
                    <p className="text-gray-600 mb-6">The course you are trying to purchase does not exist or is no longer available.</p>
                    <Link to="/courses" className="inline-block bg-[#0066CC] text-white px-6 py-3 rounded-lg hover:bg-[#004c99] transition-colors w-full">
                        Browse Other Courses
                    </Link>
                </div>
            </div>
        );
    }

    if (isSuccess) {
        return (
            <div className="min-h-screen flex items-center justify-center bg-gray-50 p-4">
                <div className="text-center bg-white p-8 rounded-xl shadow-sm border border-gray-100 max-w-md w-full">
                    <div className="w-20 h-20 bg-green-100 rounded-full flex items-center justify-center mx-auto mb-6">
                        <CheckCircle2 className="w-12 h-12 text-green-600" />
                    </div>
                    <h2 className="text-3xl font-bold text-gray-800 mb-2">
                        {isPromoEnrollment ? "You're Enrolled!" : 'Details Submitted!'}
                    </h2>
                    <p className="text-gray-600 mb-8">
                        {isPromoEnrollment
                            ? <>Your 100% promo code was applied and you’re enrolled in <strong>{course.title}</strong>. You can start learning now.</>
                            : <>Your payment details for <strong>{course.title}</strong> have been submitted for verification.
                                Our team will verify the payment and enroll you within 24 hours.</>}
                    </p>
                    <div className="space-y-3">
                        <button
                            onClick={() => navigate('/dashboard/student/my-courses')}
                            className="w-full bg-[#0066CC] text-white px-6 py-3 rounded-lg font-bold hover:bg-[#004c99] transition-colors"
                        >
                            Go to My Courses
                        </button>
                        <Link
                            to="/"
                            className="block w-full text-gray-600 hover:text-gray-800 font-medium py-2"
                        >
                            Back to Home
                        </Link>
                    </div>
                </div>
            </div>
        );
    }

    const currentPriceToPay = appliedPromo ? appliedPromo.final_price : parseFloat(course.price);
    const isFullyDiscounted = Boolean(appliedPromo && currentPriceToPay <= 0);
    const hasBanglaQrCode = Boolean(siteSettings?.bangla_qr_code);

    return (
        <div className="min-h-screen bg-gray-50 pb-20">
            <Breadcrumb
                name="Checkout"
                subtitle={`Complete your purchase for ${course.title}`}
                icon={CreditCard}
            />

            <div className="container mx-auto px-4 mt-8">
                <button
                    onClick={() => navigate(-1)}
                    className="flex items-center text-gray-600 hover:text-[#0066CC] mb-6 transition-colors group"
                >
                    <ChevronLeft className="w-5 h-5 mr-1 group-hover:-translate-x-1 transition-transform" />
                    Back to Course Details
                </button>

                <div className="flex flex-col lg:flex-row gap-8">
                    {/* Left Side: Payment Instructions and Form */}
                    <div className="flex-1 space-y-6">
                        {isFullyDiscounted ? (
                            <div className="bg-emerald-50 rounded-xl border border-emerald-200 p-6">
                                <div className="flex items-start gap-3">
                                    <CheckCircle2 className="w-6 h-6 text-emerald-600 shrink-0" />
                                    <div>
                                        <h2 className="text-lg font-bold text-emerald-800">Your course is free</h2>
                                        <p className="text-sm text-emerald-700 mt-1">
                                            Your 100% promo code covers the full price. No payment or transaction details are needed.
                                        </p>
                                    </div>
                                </div>
                            </div>
                        ) : (
                        <>
                        <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-6">
                            <h2 className="text-sm font-bold text-gray-800">Choose a payment method</h2>
                            <p className="text-xs text-gray-500 mt-1">Select how you paid for this course.</p>
                            <div className="grid sm:grid-cols-2 gap-3 mt-4">
                                <button
                                    type="button"
                                    aria-pressed={paymentMethod === 'BKASH'}
                                    onClick={() => setPaymentMethod('BKASH')}
                                    className={`flex items-center gap-3 rounded-xl border p-3 text-left transition-colors cursor-pointer ${
                                        paymentMethod === 'BKASH'
                                            ? 'border-pink-400 bg-pink-50 ring-1 ring-pink-200'
                                            : 'border-gray-200 hover:border-pink-200'
                                    }`}
                                >
                                    <span className="w-12 h-12 bg-white rounded-lg border border-gray-100 p-1.5 flex items-center justify-center shrink-0">
                                        <img src={bkashLogo} alt="" className="max-w-full max-h-full object-contain" />
                                    </span>
                                    <span>
                                        <span className="block text-sm font-bold text-gray-800">bKash</span>
                                        <span className="block text-xs text-gray-500">Pay to our merchant</span>
                                    </span>
                                </button>
                                {hasBanglaQrCode && (
                                    <button
                                        type="button"
                                        aria-pressed={paymentMethod === 'BANGLA_QR'}
                                        onClick={() => setPaymentMethod('BANGLA_QR')}
                                        className={`flex items-center gap-3 rounded-xl border p-3 text-left transition-colors cursor-pointer ${
                                            paymentMethod === 'BANGLA_QR'
                                                ? 'border-emerald-400 bg-emerald-50 ring-1 ring-emerald-200'
                                                : 'border-gray-200 hover:border-emerald-200'
                                        }`}
                                    >
                                        <span className="w-12 h-12 bg-white rounded-lg border border-gray-100 p-1.5 flex items-center justify-center shrink-0">
                                            <img src={banglaQrLogo} alt="" className="max-w-full max-h-full object-contain" />
                                        </span>
                                        <span>
                                            <span className="block text-sm font-bold text-gray-800">Bangla QR</span>
                                            <span className="block text-xs text-gray-500">Scan with a supported payment app</span>
                                        </span>
                                    </button>
                                )}
                            </div>
                        </div>

                        {/* Step 1: Instructions */}
                        <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
                            <div className={`px-6 py-4 border-b flex items-center ${
                                paymentMethod === 'BKASH'
                                    ? 'bg-pink-50 border-pink-100'
                                    : 'bg-emerald-50 border-emerald-100'
                            }`}>
                                <QrCode className={`w-5 h-5 mr-3 ${
                                    paymentMethod === 'BKASH' ? 'text-[#D12053]' : 'text-emerald-700'
                                }`} />
                                <h2 className={`text-lg font-bold ${
                                    paymentMethod === 'BKASH' ? 'text-[#D12053]' : 'text-emerald-700'
                                }`}>Step 1: Pay with {paymentMethod === 'BKASH' ? 'bKash' : 'Bangla QR'}</h2>
                            </div>

                            <div className="p-6 grid md:grid-cols-2 gap-8 items-center">
                                <div className="space-y-4">
                                    {paymentMethod === 'BKASH' ? (
                                        <div className="bg-gray-50 p-4 rounded-lg border border-gray-100">
                                            <p className="text-sm text-gray-500 mb-1">bKash Merchant Number</p>
                                            <p className="text-xl font-black text-gray-800 flex items-center gap-2">
                                                <Phone className="w-5 h-5 text-pink-500" />
                                                {siteSettings?.bkash_merchant_number || "01XXXXXXXXX"}
                                            </p>
                                        </div>
                                    ) : (
                                        <div className="bg-emerald-50 p-4 rounded-lg border border-emerald-100">
                                            <p className="text-sm font-semibold text-emerald-800">Pay securely using Bangla QR</p>
                                            <p className="text-xs text-emerald-700 mt-1">Confirm the recipient shown in your payment app before sending.</p>
                                        </div>
                                    )}

                                    <div className="space-y-2">
                                        <h4 className="font-bold text-gray-800 flex items-center gap-2">
                                            <Info className="w-4 h-4 text-blue-500" />
                                            Payment Instructions:
                                        </h4>
                                        <ul className="text-sm text-gray-600 space-y-2 list-decimal list-inside">
                                            {paymentMethod === 'BKASH' ? (
                                                <>
                                                    <li>Open the <strong>bKash App</strong> or dial <strong>*247#</strong>.</li>
                                                    <li>Select <strong>Payment</strong> and enter merchant number <strong>{siteSettings?.bkash_merchant_number || "01XXXXXXXXX"}</strong>.</li>
                                                    <li>Enter the exact amount: <strong className="text-[#D12053]">TK. {currentPriceToPay.toLocaleString()}</strong>.</li>
                                                    <li>Complete the payment and save the <strong>TrxID</strong>.</li>
                                                </>
                                            ) : (
                                                <>
                                                    <li>Open a bank or payment app that supports Bangla QR.</li>
                                                    <li>Scan the QR code and confirm the recipient details.</li>
                                                    <li>Enter the exact amount: <strong className="text-emerald-700">TK. {currentPriceToPay.toLocaleString()}</strong>.</li>
                                                    <li>Complete the payment and save its <strong>transaction/reference ID</strong>.</li>
                                                </>
                                            )}
                                        </ul>
                                    </div>
                                </div>

                                <div className="flex flex-col items-center justify-center p-6 border-2 border-dashed border-gray-200 rounded-2xl bg-gray-50">
                                    <div className="w-48 h-48 bg-white p-2 rounded-lg shadow-inner mb-4 flex items-center justify-center">
                                        {paymentMethod === 'BKASH' && siteSettings?.bkash_qr_code ? (
                                            <img
                                                src={siteSettings.bkash_qr_code}
                                                alt="bKash QR Code"
                                                className="w-full h-full object-contain"
                                            />
                                        ) : paymentMethod === 'BANGLA_QR' && siteSettings?.bangla_qr_code ? (
                                            <img
                                                src={siteSettings.bangla_qr_code}
                                                alt="Bangla QR payment code"
                                                className="w-full h-full object-contain"
                                            />
                                        ) : (
                                            <QrCode className="w-32 h-32 text-gray-300" />
                                        )}
                                    </div>
                                    <p className="text-xs text-gray-500 text-center font-medium">
                                        {paymentMethod === 'BKASH'
                                            ? 'Scan this QR code with the bKash App to pay.'
                                            : 'Scan this Bangla QR code using a supported payment app.'}
                                    </p>
                                </div>
                            </div>
                        </div>

                        {/* Step 2: Verification Form */}
                        <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
                            <div className="bg-blue-50 px-6 py-4 border-b border-blue-100 flex items-center">
                                <ShieldCheck className="w-5 h-5 text-[#0066CC] mr-3" />
                                <h2 className="text-lg font-bold text-[#0066CC]">Step 2: Submit Details</h2>
                            </div>

                            <form onSubmit={handlePayment} className="p-6 space-y-4">
                                <div>
                                    <label className="block text-sm font-bold text-gray-700 mb-1.5 items-center gap-2">
                                        <Phone className="w-4 h-4" />
                                        {paymentMethod === 'BKASH' ? 'Your bKash Number' : 'Payer Phone Number (Optional)'}
                                    </label>
                                    <input
                                        type="tel"
                                        required={paymentMethod === 'BKASH'}
                                        placeholder={paymentMethod === 'BKASH' ? 'e.g. 01XXXXXXXXX' : 'Optional'}
                                        value={senderNumber}
                                        onChange={(e) => setSenderNumber(e.target.value)}
                                        className="w-full px-4 py-3 rounded-lg border border-gray-300 focus:ring-2 focus:ring-[#0066CC] focus:border-transparent transition-all outline-none"
                                    />
                                    <p className="text-xs text-gray-400 mt-1">
                                        {paymentMethod === 'BKASH'
                                            ? 'The number you used to send the payment'
                                            : 'Optional; helps our team match the payment if provided'}
                                    </p>
                                </div>

                                <div>
                                    <label className="block text-sm font-bold text-gray-700 mb-1.5 items-center gap-2">
                                        <Hash className="w-4 h-4" />
                                        {paymentMethod === 'BKASH' ? 'Transaction ID (TrxID)' : 'Transaction / Reference ID'}
                                    </label>
                                    <input
                                        type="text"
                                        required
                                        placeholder="e.g. 9K28JL9W"
                                        value={transactionId}
                                        onChange={(e) => setTransactionId(e.target.value)}
                                        className="w-full px-4 py-3 rounded-lg border border-gray-300 focus:ring-2 focus:ring-[#0066CC] focus:border-transparent transition-all outline-none"
                                    />
                                    <p className="text-xs text-gray-400 mt-1">
                                        {paymentMethod === 'BKASH'
                                            ? 'Enter the transaction ID from your bKash SMS'
                                            : 'Enter the reference shown on your payment receipt'}
                                    </p>
                                </div>

                                <div className="bg-amber-50 p-4 rounded-lg border border-amber-100 flex items-start gap-3 mt-6">
                                    <AlertCircle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
                                    <p className="text-sm text-amber-800">
                                        Please make sure you have sent the correct amount. Incorrect details may lead to delay or cancellation of your enrollment.
                                    </p>
                                </div>
                            </form>
                        </div>
                        </>
                        )}
                    </div>

                    {/* Right Side: Order Summary */}
                    <div className="w-full lg:w-96">
                        <div className="bg-white rounded-xl shadow-sm border border-gray-100 sticky top-8">
                            <div className="p-6 border-b border-gray-100">
                                <h2 className="text-lg font-bold text-gray-800 mb-4">Order Summary</h2>

                                <div className="flex gap-4 mb-6">
                                    <div className="w-20 h-20 rounded-lg bg-gray-100 overflow-hidden shrink-0">
                                        {course.thumbnail ? (
                                            <img src={course.thumbnail} alt={course.title} className="w-full h-full object-cover" />
                                        ) : (
                                            <div className="w-full h-full flex items-center justify-center bg-[#0066CC]/10 text-[#0066CC]">
                                                <BookOpen className="w-8 h-8" />
                                            </div>
                                        )}
                                    </div>
                                    <div>
                                        <h3 className="font-bold text-gray-800 leading-tight mb-1 line-clamp-2">{course.title}</h3>
                                        <p className="text-sm text-gray-500 line-clamp-1">By {course.instructor.full_name || course.instructor.email}</p>
                                    </div>
                                </div>

                                <div className="space-y-3">
                                    <div className="flex justify-between text-gray-600">
                                        <span>Course Price</span>
                                        <span className="font-medium">TK. {parseFloat(course.price).toLocaleString()}</span>
                                    </div>

                                    {/* Applied Promo Row */}
                                    {appliedPromo && (
                                        <div className="flex justify-between text-emerald-600 font-medium text-sm">
                                            <span>Discount ({appliedPromo.discount_percentage}%)</span>
                                            <span>- TK. {appliedPromo.discount_amount.toLocaleString()}</span>
                                        </div>
                                    )}

                                    <div className="flex justify-between text-gray-600">
                                        <span>Platform Fee</span>
                                        <span className="text-green-600 font-medium">TK. 0</span>
                                    </div>

                                    {/* Promo Code Input */}
                                    <div className="pt-4 border-t border-gray-100">
                                        <label className="block text-xs font-bold text-gray-700 mb-2 flex items-center gap-1.5">
                                            <Tag className="w-3.5 h-3.5 text-violet-600" />
                                            Have a Promo Code?
                                        </label>
                                        {appliedPromo ? (
                                            <div className="bg-emerald-50 border border-emerald-200 rounded-xl p-3 flex items-center justify-between">
                                                <div>
                                                    <span className="font-bold text-emerald-800 text-sm block">
                                                        {appliedPromo.code} ({appliedPromo.discount_percentage}% OFF)
                                                    </span>
                                                    <span className="text-xs text-emerald-600">
                                                        You save TK. {appliedPromo.discount_amount.toLocaleString()}
                                                    </span>
                                                </div>
                                                <button
                                                    type="button"
                                                    onClick={handleRemovePromo}
                                                    className="text-xs text-red-500 hover:text-red-700 font-bold px-2 py-1 bg-white rounded-lg border border-red-100 shadow-sm"
                                                >
                                                    Remove
                                                </button>
                                            </div>
                                        ) : (
                                            <div className="flex gap-2">
                                                <input
                                                    type="text"
                                                    placeholder="Enter code (e.g. SAVE20)"
                                                    value={promoInput}
                                                    onChange={(e) => setPromoInput(e.target.value.toUpperCase())}
                                                    className="flex-1 px-3 py-2 bg-gray-50 border border-gray-200 rounded-lg text-sm uppercase font-mono font-bold focus:bg-white focus:ring-2 focus:ring-violet-500 outline-none"
                                                />
                                                <button
                                                    type="button"
                                                    onClick={handleApplyPromoCode}
                                                    disabled={validatingPromo || !promoInput.trim()}
                                                    className="px-4 py-2 bg-violet-600 hover:bg-violet-700 text-white font-bold text-xs rounded-lg transition-colors disabled:opacity-50 cursor-pointer"
                                                >
                                                    {validatingPromo ? 'Applying...' : 'Apply'}
                                                </button>
                                            </div>
                                        )}
                                    </div>

                                    <div className="pt-3 border-t border-gray-100 flex justify-between items-center">
                                        <span className="font-bold text-gray-800">Total</span>
                                        <span className="text-2xl font-black text-[#D12053]">
                                            TK. {currentPriceToPay.toLocaleString()}
                                        </span>
                                    </div>
                                </div>
                            </div>

                            <div className="p-6 bg-gray-50 rounded-b-xl">
                                <button
                                    onClick={handlePayment}
                                    disabled={paymentLoading || (!isFullyDiscounted && (!transactionId.trim() || (paymentMethod === 'BKASH' && !senderNumber.trim())))}
                                    className="w-full bg-[#D12053] hover:bg-[#b01a45] text-white py-4 rounded-xl font-bold text-lg shadow-lg shadow-pink-200 transition-all active:scale-95 flex items-center justify-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
                                >
                                    {paymentLoading ? (
                                        <>
                                            <div className="animate-spin rounded-full h-5 w-5 border-b-2 border-white"></div>
                                            Submitting...
                                        </>
                                    ) : (
                                        <>
                                            {isFullyDiscounted ? 'Claim Your Free Enrollment' : 'Submit for Verification'}
                                        </>
                                    )}
                                </button>
                                <p className="text-center text-xs text-gray-400 mt-4">
                                    By clicking Submit, you agree to our <Link to="/terms" className="underline">Terms of Service</Link>.
                                </p>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    );
};

export default CheckoutPage;
