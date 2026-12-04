import Player from "@/app/components/audio/Player";
import RecordingCanvas from "@/app/components/spectrograms/RecordingCanvas";
import SettingsMenu from "@/app/components/spectrograms/SettingsMenu";
import ViewportBar from "@/app/components/spectrograms/ViewportBar";
import ViewportToolbar from "@/app/components/spectrograms/ViewportToolbar";
import useSpectrogramHotkeys from "@/app/hooks/hotkeys/useSpectrogramHotkeys";
import useAudioSettings from "@/app/hooks/settings/useAudioSettings";
import useSpectrogramSettings from "@/app/hooks/settings/useSpectrogramSettings";
import RecordingSpectrogramBase from "@/lib/components/recordings/RecordingSpectrogram";
import useViewSettings from "@/lib/hooks/settings/useViewSettings";
import useSpectrogramAudio from "@/lib/hooks/spectrogram/useSpectrogramAudio";
import useSpectrogramState from "@/lib/hooks/spectrogram/useSpectrogramState";
import useRecordingViewport from "@/lib/hooks/window/useRecordingViewport";
import type { Recording, SpectrogramProps } from "@/lib/types";

export default function RecordingSpectrogram({
  recording,
  datasetUuid,
  ...props
}: {
  recording: Recording;
  datasetUuid?: string | null;
} & SpectrogramProps) {
  const state = useSpectrogramState();

  const audioSettings = useAudioSettings();

  const spectrogramSettings = useSpectrogramSettings();

  const viewSettings = useViewSettings();

  const viewport = useRecordingViewport({
    recording,
    spectrogramSettings: spectrogramSettings.settings,
    viewSettings: viewSettings.settings,
  });

  const audio = useSpectrogramAudio({
    viewport,
    recording,
    datasetUuid,
    audioSettings: audioSettings.settings,
  });

  const {
    withControls = true,
    withViewportBar = true,
    withHotKeys = true,
  } = props;

  useSpectrogramHotkeys({
    spectrogramState: state,
    audio,
    viewport,
    enabled: withHotKeys,
  });

  return (
    <RecordingSpectrogramBase
      ViewportToolbar={
        withControls ? (
          <ViewportToolbar state={state} viewport={viewport} />
        ) : undefined
      }
      Player={
        withControls ? (
          <Player
            audio={audio}
            samplerate={recording.samplerate}
            onChangeSpeed={(speed) =>
              audioSettings.dispatch({ type: "setSpeed", speed })
            }
          />
        ) : undefined
      }
      SettingsMenu={
        withControls ? (
          <SettingsMenu
            samplerate={recording.samplerate}
            audioSettings={audioSettings}
            spectrogramSettings={spectrogramSettings}
            viewSettings={viewSettings}
          />
        ) : undefined
      }
      ViewportBar={
        withViewportBar ? <ViewportBar viewport={viewport} /> : undefined
      }
      Canvas={
        <RecordingCanvas
          audioSettings={audioSettings.settings}
          spectrogramSettings={spectrogramSettings.settings}
          state={state}
          recording={recording}
          datasetUuid={datasetUuid}
          audio={audio}
          viewport={viewport}
          height={props.height}
        />
      }
    />
  );
}
