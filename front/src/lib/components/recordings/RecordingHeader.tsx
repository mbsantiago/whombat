import { RecordingIcon } from "@/lib/components/icons";
import { H3 } from "@/lib/components/ui/Headings";
import type { Recording } from "@/lib/types";

import RecordingDate from "./RecordingDate";
import RecordingLocation from "./RecordingLocation";
import RecordingTime from "./RecordingTime";

export default function RecordingHeader({
  recording,
  recordingPath,
  disabled = false,
  onRecordingUpdate,
  onRecordingClick,
}: {
  recording: Recording;
  recordingPath?: string;
  disabled?: boolean;
  onRecordingUpdate?: (data: Partial<Recording>) => void;
  onRecordingClick?: () => void;
}) {
  return (
    <div className="flex overflow-x-auto flex-row gap-x-6 items-center w-full">
      <div className="inline-flex items-center">
        <RecordingIcon className="inline-block mr-1 w-5 h-5 text-stone-500" />
        <H3 className="max-w-xl whitespace-nowrap">
          <button
            type="button"
            className="overflow-hidden w-full text-ellipsis"
            onClick={onRecordingClick}
          >
            {recordingPath ?? recording.uuid}
          </button>
        </H3>
      </div>
      <RecordingLocation
        latitude={recording.latitude}
        longitude={recording.longitude}
        disabled={disabled}
        onChange={onRecordingUpdate}
      />
      <RecordingTime
        disabled={disabled}
        time={recording.time}
        onChange={onRecordingUpdate}
      />
      <RecordingDate
        disabled={disabled}
        date={recording.date}
        onChange={onRecordingUpdate}
      />
    </div>
  );
}
