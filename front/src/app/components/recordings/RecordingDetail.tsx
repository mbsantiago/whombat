import RecordingDetailBase from "@/lib/components/recordings/RecordingDetail";
import RecordingMap from "@/lib/components/recordings/RecordingMap";
import RecordingMediaInfo from "@/lib/components/recordings/RecordingMediaInfo";
import type { RecordingWithPath } from "@/lib/types";

import RecordingActions from "./RecordingActions";
import RecordingHeader from "./RecordingHeader";
import RecordingNotes from "./RecordingNotes";
import RecordingSpectrogram from "./RecordingSpectrogram";
import RecordingTagBar from "./RecordingTagBar";

export default function RecordingDetail({
  recording,
  datasetUuid,
}: {
  recording: RecordingWithPath;
  datasetUuid?: string | null;
}) {
  return (
    <RecordingDetailBase
      RecordingHeader={
        <RecordingHeader
          recording={recording}
          recordingPath={recording.path}
          datasetUuid={datasetUuid}
        />
      }
      RecordingTagBar={
        <RecordingTagBar recording={recording} datasetUuid={datasetUuid} />
      }
      RecordingSpectrogram={
        <RecordingSpectrogram recording={recording} datasetUuid={datasetUuid} />
      }
      RecordingNotes={
        <RecordingNotes recording={recording} datasetUuid={datasetUuid} />
      }
      RecordingActions={
        <RecordingActions recording={recording} datasetUuid={datasetUuid} />
      }
      RecordingMediaInfo={<RecordingMediaInfo recording={recording} />}
      RecordingMap={<RecordingMap recording={recording} />}
    />
  );
}
