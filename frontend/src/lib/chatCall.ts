import { useCallback, useEffect, useRef, useState } from "react";

export type CallKind = "audio" | "video";
export type CallPhase = "idle" | "calling" | "incoming" | "active";

export interface CallSignal {
  type: string;
  from_user_id?: string;
  from_name?: string;
  payload?: Record<string, unknown>;
}

const ICE_SERVERS: RTCIceServer[] = [
  { urls: "stun:stun.l.google.com:19302" },
  { urls: "stun:stun1.l.google.com:19302" },
];

export interface ChatCall {
  phase: CallPhase;
  kind: CallKind;
  peerName: string;
  localStream: MediaStream | null;
  remoteStream: MediaStream | null;
  isMuted: boolean;
  isCameraOff: boolean;
  error: string | null;
  start: (kind: CallKind) => Promise<void>;
  accept: () => Promise<void>;
  decline: () => void;
  hangup: () => void;
  toggleMute: () => void;
  toggleCamera: () => void;
  clearError: () => void;
  handleSignal: (signal: CallSignal) => void;
}

/**
 * One-to-one WebRTC call inside an existing chat conversation.
 * SDP offers/answers and ICE candidates go through the chat WebSocket;
 * the backend only relays them and stores nothing.
 */
export function useChatCall(
  send: (message: Record<string, unknown>) => boolean,
  selfId?: string,
): ChatCall {
  const sendRef = useRef(send);
  sendRef.current = send;

  const [phase, setPhase] = useState<CallPhase>("idle");
  const [kind, setKind] = useState<CallKind>("audio");
  const [peerName, setPeerName] = useState("");
  const [localStream, setLocalStream] = useState<MediaStream | null>(null);
  const [remoteStream, setRemoteStream] = useState<MediaStream | null>(null);
  const [isMuted, setIsMuted] = useState(false);
  const [isCameraOff, setIsCameraOff] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const phaseRef = useRef<CallPhase>("idle");
  const pcRef = useRef<RTCPeerConnection | null>(null);
  const localRef = useRef<MediaStream | null>(null);
  const peerNameRef = useRef("");
  const remoteReadyRef = useRef(false);
  const queuedCandidates = useRef<RTCIceCandidateInit[]>([]);
  const offerRef = useRef<{ kind: CallKind; sdp: RTCSessionDescriptionInit } | null>(null);

  const updatePhase = useCallback((next: CallPhase) => {
    phaseRef.current = next;
    setPhase(next);
  }, []);

  const cleanup = useCallback(() => {
    const pc = pcRef.current;
    if (pc) {
      pc.onicecandidate = null;
      pc.ontrack = null;
      pc.onconnectionstatechange = null;
      pc.close();
      pcRef.current = null;
    }
    localRef.current?.getTracks().forEach((track) => track.stop());
    localRef.current = null;
    queuedCandidates.current = [];
    remoteReadyRef.current = false;
    offerRef.current = null;
    peerNameRef.current = "";
    setLocalStream(null);
    setRemoteStream(null);
    setIsMuted(false);
    setIsCameraOff(false);
    updatePhase("idle");
  }, [updatePhase]);

  useEffect(() => cleanup, [cleanup]);

  const createPeer = useCallback(() => {
    const pc = new RTCPeerConnection({ iceServers: ICE_SERVERS });
    pc.onicecandidate = (event) => {
      if (event.candidate) {
        sendRef.current({
          type: "call.ice",
          payload: { candidate: event.candidate.toJSON() },
        });
      }
    };
    pc.ontrack = (event) => {
      const stream = event.streams[0] ?? new MediaStream([event.track]);
      setRemoteStream(stream);
    };
    pc.onconnectionstatechange = () => {
      if (pc.connectionState === "failed") {
        setError("The call connection failed. Please try again.");
        cleanup();
      }
    };
    pcRef.current = pc;
    return pc;
  }, [cleanup]);

  const openMedia = useCallback(async (mode: CallKind) => {
    if (!navigator.mediaDevices?.getUserMedia) {
      throw new Error("This browser cannot make calls.");
    }
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: true,
      video: mode === "video",
    });
    localRef.current = stream;
    setLocalStream(stream);
    return stream;
  }, []);

  const start = useCallback(
    async (mode: CallKind) => {
      if (phaseRef.current !== "idle") return;
      setError(null);
      setKind(mode);
      setPeerName("");
      peerNameRef.current = "";
      updatePhase("calling");
      try {
        const stream = await openMedia(mode);
        const pc = createPeer();
        stream.getTracks().forEach((track) => pc.addTrack(track, stream));
        const offer = await pc.createOffer();
        await pc.setLocalDescription(offer);
        sendRef.current({
          type: "call.offer",
          payload: { kind: mode, sdp: pc.localDescription?.toJSON() },
        });
      } catch (err) {
        setError(
          err instanceof Error && err.name === "NotAllowedError"
            ? "Allow microphone and camera access to call."
            : err instanceof Error
              ? err.message
              : "Could not start the call.",
        );
        cleanup();
      }
    },
    [cleanup, createPeer, openMedia, updatePhase],
  );

  const accept = useCallback(async () => {
    const offer = offerRef.current;
    if (phaseRef.current !== "incoming" || !offer) return;
    setError(null);
    try {
      const stream = await openMedia(offer.kind);
      const pc = createPeer();
      stream.getTracks().forEach((track) => pc.addTrack(track, stream));
      await pc.setRemoteDescription(offer.sdp);
      remoteReadyRef.current = true;
      for (const candidate of queuedCandidates.current) {
        await pc.addIceCandidate(candidate).catch(() => undefined);
      }
      queuedCandidates.current = [];
      const answer = await pc.createAnswer();
      await pc.setLocalDescription(answer);
      sendRef.current({
        type: "call.answer",
        payload: { sdp: pc.localDescription?.toJSON() },
      });
      updatePhase("active");
    } catch (err) {
      sendRef.current({ type: "call.reject", payload: {} });
      setError(
        err instanceof Error && err.name === "NotAllowedError"
          ? "Allow microphone and camera access to answer."
          : err instanceof Error
            ? err.message
            : "Could not answer the call.",
      );
      cleanup();
    }
  }, [cleanup, createPeer, openMedia, updatePhase]);

  const decline = useCallback(() => {
    sendRef.current({ type: "call.reject", payload: {} });
    cleanup();
  }, [cleanup]);

  const hangup = useCallback(() => {
    if (phaseRef.current !== "idle") {
      sendRef.current({ type: "call.hangup", payload: {} });
    }
    cleanup();
  }, [cleanup]);

  const toggleMute = useCallback(() => {
    const tracks = localRef.current?.getAudioTracks() ?? [];
    const next = !tracks.every((track) => track.enabled === false);
    tracks.forEach((track) => {
      track.enabled = !next;
    });
    setIsMuted(next);
  }, []);

  const toggleCamera = useCallback(() => {
    const tracks = localRef.current?.getVideoTracks() ?? [];
    const next = !tracks.every((track) => track.enabled === false);
    tracks.forEach((track) => {
      track.enabled = !next;
    });
    setIsCameraOff(next);
  }, []);

  const clearError = useCallback(() => setError(null), []);

  const handleSignal = useCallback(
    (signal: CallSignal) => {
      if (!signal.from_user_id || signal.from_user_id === selfId) return;
      const sdp = signal.payload?.sdp as RTCSessionDescriptionInit | undefined;

      switch (signal.type) {
        case "call.offer": {
          if (phaseRef.current !== "idle" || !sdp) {
            sendRef.current({ type: "call.busy", payload: {} });
            return;
          }
          const mode: CallKind = signal.payload?.kind === "video" ? "video" : "audio";
          const name = signal.from_name || "Astrologer";
          setKind(mode);
          setPeerName(name);
          peerNameRef.current = name;
          setError(null);
          offerRef.current = { kind: mode, sdp };
          updatePhase("incoming");
          return;
        }
        case "call.answer": {
          const pc = pcRef.current;
          if (!pc || !sdp || phaseRef.current !== "calling") return;
          void pc
            .setRemoteDescription(sdp)
            .then(async () => {
              remoteReadyRef.current = true;
              for (const candidate of queuedCandidates.current) {
                await pc.addIceCandidate(candidate).catch(() => undefined);
              }
              queuedCandidates.current = [];
              updatePhase("active");
            })
            .catch(() => {
              setError("Could not connect the call.");
              cleanup();
            });
          return;
        }
        case "call.ice": {
          const candidate = signal.payload?.candidate as RTCIceCandidateInit | undefined;
          if (!candidate) return;
          const pc = pcRef.current;
          if (pc && remoteReadyRef.current) {
            void pc.addIceCandidate(candidate).catch(() => undefined);
          } else {
            queuedCandidates.current.push(candidate);
          }
          return;
        }
        case "call.hangup": {
          cleanup();
          return;
        }
        case "call.reject": {
          cleanup();
          setError("The call was declined.");
          return;
        }
        case "call.busy": {
          cleanup();
          setError("The other person is on another call.");
          return;
        }
        default:
          return;
      }
    },
    [cleanup, selfId, updatePhase],
  );

  return {
    phase,
    kind,
    peerName,
    localStream,
    remoteStream,
    isMuted,
    isCameraOff,
    error,
    start,
    accept,
    decline,
    hangup,
    toggleMute,
    toggleCamera,
    clearError,
    handleSignal,
  };
}
