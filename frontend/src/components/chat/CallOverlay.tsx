import { useEffect, useRef } from "react";

import { Button } from "@/components/ui/Button";
import {
  MicIcon,
  MicOffIcon,
  PhoneIcon,
  VideoIcon,
  VideoOffIcon,
} from "@/components/ui/icons";
import type { ChatCall } from "@/lib/chatCall";

interface CallOverlayProps {
  call: ChatCall;
}

export function CallOverlay({ call }: CallOverlayProps) {
  const remoteRef = useRef<HTMLVideoElement | null>(null);
  const localRef = useRef<HTMLVideoElement | null>(null);

  useEffect(() => {
    if (remoteRef.current) remoteRef.current.srcObject = call.remoteStream;
  }, [call.remoteStream, call.phase]);

  useEffect(() => {
    if (localRef.current) localRef.current.srcObject = call.localStream;
  }, [call.localStream, call.phase]);

  if (call.phase === "idle") {
    return call.error ? (
      <div className="fixed bottom-6 left-1/2 z-50 w-[min(90vw,360px)] -translate-x-1/2 rounded-md bg-maroon px-4 py-3 text-sm text-ivory shadow-lg">
        <div className="flex items-start justify-between gap-3">
          <p>{call.error}</p>
          <button
            type="button"
            onClick={call.clearError}
            className="text-xs text-ivory/80 underline"
          >
            Close
          </button>
        </div>
      </div>
    ) : null;
  }

  if (call.phase === "incoming") {
    return (
      <div className="fixed inset-0 z-50 flex items-center justify-center bg-maroon/70 px-4 backdrop-blur-sm">
        <div className="w-full max-w-sm rounded-lg bg-ivory p-6 text-center shadow-xl">
          <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-cream text-burgundy">
            {call.kind === "video" ? (
              <VideoIcon className="h-7 w-7" />
            ) : (
              <PhoneIcon className="h-7 w-7" />
            )}
          </div>
          <p className="mt-4 font-serif text-xl text-maroon">{call.peerName}</p>
          <p className="mt-1 text-sm text-warm-grey">
            Incoming {call.kind === "video" ? "video" : "audio"} call
          </p>
          <div className="mt-6 flex justify-center gap-3">
            <Button variant="ghost" onClick={call.decline}>
              Decline
            </Button>
            <Button onClick={() => void call.accept()}>Accept</Button>
          </div>
        </div>
      </div>
    );
  }

  const videoCall = call.kind === "video";

  return (
    <div className="fixed inset-0 z-50 flex flex-col bg-[#2b1a17] text-ivory">
      <div className="flex items-center justify-between px-4 py-3 text-sm">
        <span className="font-medium">{call.peerName || "Calling…"}</span>
        <span className="text-ivory/70">
          {call.phase === "calling" ? "Ringing…" : "In call"}
        </span>
      </div>

      <div className="relative flex flex-1 items-center justify-center overflow-hidden">
        <video
          ref={remoteRef}
          autoPlay
          playsInline
          className={`h-full w-full bg-[#1b100e] object-cover ${
            videoCall ? "" : "hidden"
          }`}
        />
        {!videoCall ? (
          <div className="text-center">
            <div className="mx-auto flex h-24 w-24 items-center justify-center rounded-full bg-burgundy/60 font-serif text-3xl">
              {(call.peerName || "A").slice(0, 1).toUpperCase()}
            </div>
            <p className="mt-4 font-serif text-2xl">{call.peerName}</p>
            <p className="mt-1 text-sm text-ivory/60">Audio call</p>
          </div>
        ) : null}

        {videoCall ? (
          <video
            ref={localRef}
            autoPlay
            playsInline
            muted
            className="absolute bottom-4 right-4 h-32 w-24 rounded-md border border-ivory/30 object-cover shadow-lg sm:h-40 sm:w-28"
          />
        ) : null}
      </div>

      <div className="flex items-center justify-center gap-3 px-4 py-6">
        <button
          type="button"
          onClick={call.toggleMute}
          aria-label={call.isMuted ? "Unmute" : "Mute"}
          className="flex h-12 w-12 items-center justify-center rounded-full bg-ivory/15 hover:bg-ivory/25"
        >
          {call.isMuted ? <MicOffIcon /> : <MicIcon />}
        </button>
        {videoCall ? (
          <button
            type="button"
            onClick={call.toggleCamera}
            aria-label={call.isCameraOff ? "Turn camera on" : "Turn camera off"}
            className="flex h-12 w-12 items-center justify-center rounded-full bg-ivory/15 hover:bg-ivory/25"
          >
            {call.isCameraOff ? <VideoOffIcon /> : <VideoIcon />}
          </button>
        ) : null}
        <button
          type="button"
          onClick={call.hangup}
          aria-label="End call"
          className="flex h-12 w-12 items-center justify-center rounded-full bg-burgundy hover:bg-maroon"
        >
          <PhoneIcon className="h-5 w-5 rotate-[135deg]" />
        </button>
      </div>
    </div>
  );
}
