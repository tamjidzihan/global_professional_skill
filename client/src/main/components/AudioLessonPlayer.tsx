import { useEffect, useRef, useState, type ChangeEvent } from 'react';
import {
    AlertCircle,
    ChevronsLeft,
    ChevronsRight,
    ChevronUp,
    Headphones,
    LoaderCircle,
    Pause,
    Play,
    Volume2,
    VolumeX,
} from 'lucide-react';
import { getLessonAudio } from '../../lib/api';

interface AudioLessonPlayerProps {
    courseId: string;
    sectionId: string;
    lessonId: string;
    title: string;
    compact?: boolean;
    showTitle?: boolean;
    onPlaybackRequest?: (
        lessonId: string,
        audio: HTMLAudioElement,
    ) => (() => boolean) | undefined;
    onPlaybackEnded?: (lessonId: string, audio: HTMLAudioElement | null) => void;
}

const formatTime = (seconds: number) => {
    if (!Number.isFinite(seconds)) return '0:00';
    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor(seconds / 60);
    const remainingSeconds = Math.floor(seconds % 60).toString().padStart(2, '0');
    return hours
        ? `${hours}:${String(minutes % 60).padStart(2, '0')}:${remainingSeconds}`
        : `${minutes}:${remainingSeconds}`;
};

const PLAYBACK_RATES = [0.75, 1, 1.25, 1.5, 1.75, 2];

export default function AudioLessonPlayer({
    courseId,
    sectionId,
    lessonId,
    title,
    compact = false,
    showTitle = true,
    onPlaybackRequest,
    onPlaybackEnded,
}: AudioLessonPlayerProps) {
    const audioRef = useRef<HTMLAudioElement>(null);
    const objectUrlRef = useRef<string | null>(null);
    const isCurrentRequestRef = useRef<() => boolean>(() => false);
    const onPlaybackEndedRef = useRef(onPlaybackEnded);
    const [isLoading, setIsLoading] = useState(false);
    const [isPlaying, setIsPlaying] = useState(false);
    const [currentTime, setCurrentTime] = useState(0);
    const [duration, setDuration] = useState(0);
    const [volume, setVolume] = useState(1);
    const [isMuted, setIsMuted] = useState(false);
    const [playbackRate, setPlaybackRate] = useState(1);
    const [error, setError] = useState('');
    const [showControls, setShowControls] = useState(false);

    onPlaybackEndedRef.current = onPlaybackEnded;

    useEffect(() => () => {
        const audio = audioRef.current;
        audio?.pause();
        onPlaybackEndedRef.current?.(lessonId, audio);
        if (objectUrlRef.current) URL.revokeObjectURL(objectUrlRef.current);
    }, [lessonId]);

    const togglePlayback = async () => {
        const audio = audioRef.current;
        if (!audio || isLoading) return;

        if (!audio.paused) {
            audio.pause();
            onPlaybackEnded?.(lessonId, audio);
            return;
        }

        const isCurrentRequest =
            onPlaybackRequest?.(lessonId, audio) ?? (() => true);
        isCurrentRequestRef.current = isCurrentRequest;
        setShowControls(true);
        setError('');

        try {
            if (!audio.src) {
                setIsLoading(true);
                const response = await getLessonAudio(courseId, sectionId, lessonId);
                if (!isCurrentRequest()) return;

                objectUrlRef.current = URL.createObjectURL(response.data);
                audio.src = objectUrlRef.current;
            }

            if (!isCurrentRequest()) return;
            await audio.play();
            if (!isCurrentRequest()) audio.pause();
        } catch {
            onPlaybackEnded?.(lessonId, audio);
            setError('Audio could not be loaded. Please try again.');
        } finally {
            setIsLoading(false);
        }
    };

    const handlePlay = () => {
        if (!isCurrentRequestRef.current()) {
            audioRef.current?.pause();
            return;
        }
        setIsPlaying(true);
    };

    const handleEnded = () => {
        setIsPlaying(false);
        setCurrentTime(0);
        onPlaybackEnded?.(lessonId, audioRef.current);
    };

    const handleSeek = (event: ChangeEvent<HTMLInputElement>) => {
        const audio = audioRef.current;
        if (!audio) return;
        const nextTime = Number(event.target.value);
        audio.currentTime = nextTime;
        setCurrentTime(nextTime);
    };

    const handleVolumeChange = (event: ChangeEvent<HTMLInputElement>) => {
        const nextVolume = Number(event.target.value);
        setVolume(nextVolume);
        setIsMuted(nextVolume === 0);
        if (audioRef.current) {
            audioRef.current.volume = nextVolume;
            audioRef.current.muted = nextVolume === 0;
        }
    };

    const toggleMute = () => {
        const audio = audioRef.current;
        const nextMuted = !isMuted;
        setIsMuted(nextMuted);
        if (audio) {
            audio.muted = nextMuted;
            if (!nextMuted && audio.volume === 0) {
                audio.volume = volume || 1;
                setVolume(volume || 1);
            }
        } else if (!nextMuted && volume === 0) {
            setVolume(1);
        }
    };

    const seekBy = (seconds: number) => {
        const audio = audioRef.current;
        if (!audio || !Number.isFinite(duration)) return;
        const nextTime = Math.min(duration, Math.max(0, audio.currentTime + seconds));
        audio.currentTime = nextTime;
        setCurrentTime(nextTime);
    };

    const handlePlaybackRateChange = (event: ChangeEvent<HTMLSelectElement>) => {
        const nextRate = Number(event.target.value);
        setPlaybackRate(nextRate);
        if (audioRef.current) audioRef.current.playbackRate = nextRate;
    };

    const setAudioDuration = (audio: HTMLAudioElement) => {
        setDuration(audio.duration);
        audio.volume = volume;
        audio.muted = isMuted;
        audio.playbackRate = playbackRate;
    };

    const progress = duration > 0 ? Math.min(100, (currentTime / duration) * 100) : 0;

    return (
        <div className={`${showTitle ? 'w-full' : 'w-auto'} ${compact ? (showTitle ? 'rounded-none px-4 py-3 hover:bg-gray-50 border-b last:border-b-0 border-gray-50' : 'relative') : 'rounded-xl border border-violet-100 bg-linear-to-r from-violet-50/80 to-white p-3 sm:p-4'}`}>
            <audio
                ref={audioRef}
                preload="none"
                onPlay={handlePlay}
                onPause={() => setIsPlaying(false)}
                onTimeUpdate={(event) => setCurrentTime(event.currentTarget.currentTime)}
                onLoadedMetadata={(event) => setAudioDuration(event.currentTarget)}
                onDurationChange={(event) => setAudioDuration(event.currentTarget)}
                onEnded={handleEnded}
                onContextMenu={(event) => event.preventDefault()}
            />
            {showTitle && (
                <div className="flex items-center gap-3">
                    <div className={`${compact ? 'h-4 w-4' : 'h-10 w-10 rounded-xl bg-violet-100'} flex shrink-0 items-center justify-center text-violet-700`}>
                        <Headphones className={`${compact ? 'h-4 w-4' : 'h-5 w-5'}`} aria-hidden="true" />
                    </div>
                    <div className="min-w-0 flex-1">
                        <p className="truncate text-sm font-semibold text-gray-800">{title}</p>
                        {!compact && (
                            <p className="flex items-center gap-1.5 text-[11px] text-gray-500">
                                <span className={`h-1.5 w-1.5 rounded-full ${isPlaying ? 'bg-emerald-500 animate-pulse' : 'bg-gray-300'}`} />
                                {isPlaying ? 'Now playing' : 'Audio lesson'}
                                {duration > 0 && <span>· {formatTime(duration)}</span>}
                            </p>
                        )}
                    </div>
                    {!showControls && <button
                        type="button"
                        onClick={togglePlayback}
                        disabled={isLoading}
                        aria-label={`${isPlaying ? 'Pause' : 'Play'} ${title}`}
                        className={`${compact ? 'h-8 w-8 bg-violet-50 text-violet-700 hover:bg-violet-100' : 'h-10 w-10 bg-violet-600 text-white hover:bg-violet-700 shadow-sm'} flex shrink-0 items-center justify-center  rounded-full transition disabled:cursor-wait disabled:opacity-70 cursor-pointer`}
                    >
                        {isLoading ? (
                            <LoaderCircle className="h-4 w-4 animate-spin" />
                        ) : isPlaying ? (
                            <Pause className="h-4 w-4 fill-current" />
                        ) : (
                            <Play className="h-4 w-4 fill-current" />
                        )}
                    </button>}
                </div>
            )}
            {compact && !showTitle && !showControls && (
                <button
                    type="button"
                    onClick={togglePlayback}
                    disabled={isLoading}
                    aria-label={`${isPlaying ? 'Pause' : 'Play'} ${title}`}
                    className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-violet-50 text-violet-700 transition hover:bg-violet-100 disabled:cursor-wait disabled:opacity-70 cursor-pointer"
                >
                    {isLoading ? (
                        <LoaderCircle className="h-4 w-4 animate-spin" />
                    ) : isPlaying ? (
                        <Pause className="h-4 w-4 fill-current " />
                    ) : (
                        <Play className="h-4 w-4 fill-current" />
                    )}
                </button>
            )}

            {showControls && (
                <div className={`${compact ? (showTitle ? 'mt-3' : 'absolute right-0 top-full z-10 mt-1 w-72 rounded-xl border border-gray-100 bg-white p-3 shadow-xl') : 'mt-4 border-t border-violet-100 pt-3'}`}>
                    {compact && !showTitle && (
                        <div className="mb-2 flex items-center justify-between">
                            <span className="text-xs font-semibold text-gray-700">Audio controls</span>
                            <button
                                type="button"
                                onClick={() => {
                                    audioRef.current?.pause();
                                    onPlaybackEnded?.(lessonId, audioRef.current);
                                    setShowControls(false);
                                }}
                                aria-label={`Hide player for ${title}`}
                                className="rounded p-1 text-gray-400 hover:bg-gray-100 hover:text-gray-600 cursor-pointer"
                            >
                                <ChevronUp className="h-4 w-4" />
                            </button>
                        </div>
                    )}
                    {compact && showTitle && (
                        <div className="mb-2 flex items-center justify-between">
                            <span className="inline-flex items-center gap-1.5 text-[10px] font-medium text-gray-500">
                                <span className={`h-1.5 w-1.5 rounded-full ${isPlaying ? 'bg-emerald-500 animate-pulse' : 'bg-gray-300'}`} />
                                {isPlaying ? 'Playing' : 'Paused'}
                            </span>
                            <span className="text-[10px] text-gray-400">
                                {duration ? `${Math.round(progress)}% complete` : 'Preparing audio'}
                            </span>
                        </div>
                    )}
                    <div className="flex items-center gap-2.5">
                        <button
                            type="button"
                            onClick={togglePlayback}
                            disabled={isLoading}
                            aria-label={`${isPlaying ? 'Pause' : 'Play'} ${title}`}
                            title={isPlaying ? 'Pause' : 'Play'}
                            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-violet-600 text-white shadow-sm transition hover:bg-violet-700 disabled:cursor-wait disabled:opacity-70 cursor-pointer"
                        >
                            {isLoading ? (
                                <LoaderCircle className="h-4 w-4 animate-spin" />
                            ) : isPlaying ? (
                                <Pause className="h-4 w-4 fill-current" />
                            ) : (
                                <Play className="h-4 w-4 fill-current" />
                            )}
                        </button>
                        <span className="w-10 text-right text-[11px] font-medium tabular-nums text-gray-600">
                            {formatTime(currentTime)}
                        </span>
                        <input
                            type="range"
                            min="0"
                            max={duration || 0}
                            step="0.1"
                            value={Math.min(currentTime, duration || 0)}
                            onChange={handleSeek}
                            disabled={!duration}
                            aria-label={`Seek through ${title}`}
                            className="h-1.5 min-w-0 flex-1 cursor-pointer accent-violet-600 disabled:cursor-default"
                        />
                        <span className="w-10 text-[11px] tabular-nums text-gray-500">
                            {formatTime(duration)}
                        </span>
                    </div>
                    <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-1.5">
                            <button
                                type="button"
                                onClick={() => seekBy(-10)}
                                disabled={!duration}
                                aria-label="Rewind 10 seconds"
                                title="Rewind 10 seconds"
                                className="inline-flex h-8 items-center gap-1 rounded-lg px-2 text-xs font-medium text-gray-600 transition hover:bg-violet-50 hover:text-violet-700 disabled:cursor-default disabled:opacity-40 cursor-pointer"
                            >
                                <ChevronsLeft className="h-6 w-6" />
                                10
                            </button>
                            <button
                                type="button"
                                onClick={() => seekBy(10)}
                                disabled={!duration}
                                aria-label="Forward 10 seconds"
                                title="Forward 10 seconds"
                                className="inline-flex h-8 items-center gap-1 rounded-lg px-2 text-xs font-medium text-gray-600 transition hover:bg-violet-50 hover:text-violet-700 disabled:cursor-default disabled:opacity-40 cursor-pointer"
                            >
                                10
                                <ChevronsRight className="h-6 w-6" />
                            </button>
                            <div className="ml-1 flex items-center gap-1">
                                <button
                                    type="button"
                                    onClick={toggleMute}
                                    aria-label={isMuted ? 'Unmute audio' : 'Mute audio'}
                                    title={isMuted ? 'Unmute' : 'Mute'}
                                    className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-gray-500 transition hover:bg-violet-50 hover:text-violet-700"
                                >
                                    {isMuted || volume === 0
                                        ? <VolumeX className="h-4 w-4" />
                                        : <Volume2 className="h-4 w-4" />}
                                </button>
                                <input
                                    type="range"
                                    min="0"
                                    max="1"
                                    step="0.01"
                                    value={isMuted ? 0 : volume}
                                    onChange={handleVolumeChange}
                                    aria-label={`Volume for ${title}`}
                                    className="h-1.5 w-16 cursor-pointer accent-violet-600 sm:w-20"
                                />
                                <span className="w-7 text-right text-[10px] tabular-nums text-gray-500">
                                    {Math.round((isMuted ? 0 : volume) * 100)}%
                                </span>
                            </div>
                        </div>
                        <label className="flex h-8 items-center gap-1.5 rounded-lg border border-gray-100 px-2 text-xs text-gray-600">
                            <span className="sr-only">Playback speed</span>
                            <span aria-hidden="true">Speed</span>
                            <select
                                value={playbackRate}
                                onChange={handlePlaybackRateChange}
                                aria-label={`Playback speed for ${title}`}
                                className="cursor-pointer bg-transparent font-semibold text-gray-700 outline-none"
                            >
                                {PLAYBACK_RATES.map((rate) => (
                                    <option key={rate} value={rate}>{rate}×</option>
                                ))}
                            </select>
                        </label>
                    </div>
                </div>
            )}

            {error && (
                <p role="alert" className="mt-2 flex items-center gap-1.5 text-xs text-rose-600">
                    <AlertCircle className="h-3.5 w-3.5 shrink-0" />
                    {error}
                </p>
            )}
        </div>
    );
}
