import {
  AcademicCapIcon,
  AdjustmentsVerticalIcon,
  ArchiveBoxIcon,
  ArrowDownOnSquareIcon,
  ArrowLeftIcon,
  ArrowPathIcon,
  ArrowPathRoundedSquareIcon,
  ArrowsUpDownIcon,
  ArrowRightEndOnRectangleIcon,
  ArrowRightIcon,
  ArrowTopRightOnSquareIcon,
  ArrowTrendingUpIcon,
  ArrowUpOnSquareIcon,
  ArrowUturnLeftIcon,
  ArrowsPointingOutIcon,
  Bars2Icon,
  BarsArrowDownIcon,
  BarsArrowUpIcon,
  BellAlertIcon,
  BoltIcon,
  CalendarDaysIcon,
  CalendarIcon,
  ChartBarSquareIcon,
  ChatBubbleBottomCenterTextIcon,
  ChatBubbleLeftRightIcon,
  CheckCircleIcon,
  CheckIcon,
  ChevronLeftIcon,
  ChevronRightIcon,
  ChevronUpDownIcon,
  ClipboardDocumentCheckIcon,
  ClipboardDocumentListIcon,
  ClockIcon,
  Cog8ToothIcon,
  CpuChipIcon,
  CursorArrowRaysIcon,
  DocumentDuplicateIcon,
  DocumentIcon,
  DocumentMagnifyingGlassIcon,
  DocumentPlusIcon,
  EllipsisHorizontalIcon,
  ExclamationTriangleIcon,
  EyeIcon,
  FaceFrownIcon,
  FlagIcon,
  FolderPlusIcon,
  FunnelIcon,
  GlobeAmericasIcon,
  GlobeAsiaAustraliaIcon,
  GlobeEuropeAfricaIcon,
  HandRaisedIcon,
  HomeIcon,
  InboxIcon,
  InformationCircleIcon,
  LinkIcon,
  ListBulletIcon,
  MagnifyingGlassIcon,
  MagnifyingGlassPlusIcon,
  MapPinIcon,
  NoSymbolIcon,
  PauseIcon,
  PencilIcon,
  PencilSquareIcon,
  PlayIcon,
  PlusIcon,
  PresentationChartLineIcon,
  PuzzlePieceIcon,
  QuestionMarkCircleIcon,
  RectangleStackIcon,
  ShieldCheckIcon,
  SignalIcon,
  SpeakerWaveIcon,
  Square2StackIcon,
  Squares2X2Icon,
  SquaresPlusIcon,
  SunIcon,
  SwatchIcon,
  TagIcon,
  TrashIcon,
  TrophyIcon,
  UserGroupIcon,
  UserIcon,
  WrenchIcon,
  WrenchScrewdriverIcon,
  XMarkIcon,
} from "@heroicons/react/24/outline";
import Image, { getImageProps } from "next/image";
import { type ComponentProps, type HTMLProps } from "react";

function WhombatIcon({
  width,
  ...props
}: Omit<ComponentProps<typeof Image>, "src" | "alt" | "width" | "height"> & {
  width: number;
}) {
  const common = {
    alt: "Whombat Logo",
    width,
    height: Math.round((width * 2) / 3),
    loading: "eager" as const,
    ...props,
    style: { height: "auto", ...props.style },
  };
  const { props: light } = getImageProps({ ...common, src: "/whombat.svg" });
  const { props: dark } = getImageProps({
    ...common,
    src: "/whombat_dark.svg",
  });
  // The bat is black, so the dark theme uses a light variant. A single <img>
  // inside <picture> keeps caller classes (e.g. `inline`) on the image.
  return (
    <picture>
      <source
        media="(prefers-color-scheme: dark)"
        srcSet={dark.srcSet ?? dark.src}
      />
      {/* eslint-disable-next-line next/no-img-element */}
      <img {...light} />
    </picture>
  );
}

function BoundingBoxIcon(props: HTMLProps<SVGSVGElement>) {
  return (
    <svg
      {...props}
      viewBox="-1.6 -1.6 19.20 19.20"
      xmlns="http://www.w3.org/2000/svg"
      fill="currentColor"
      transform="rotate(0)matrix(1, 0, 0, 1, 0, 0)"
      stroke="currentColor"
      strokeWidth="0.16"
    >
      <g id="SVGRepo_bgCarrier" strokeWidth="0"></g>
      <g
        id="SVGRepo_tracerCarrier"
        strokeLinecap="round"
        strokeLinejoin="round"
      ></g>
      <g id="SVGRepo_iconCarrier">
        {" "}
        <path d="M5 2V0H0v5h2v6H0v5h5v-2h6v2h5v-5h-2V5h2V0h-5v2H5zm6 1v2h2v6h-2v2H5v-2H3V5h2V3h6zm1-2h3v3h-3V1zm3 11v3h-3v-3h3zM4 15H1v-3h3v3zM1 4V1h3v3H1z"></path>{" "}
      </g>
    </svg>
  );
}
function PointIcon(props: HTMLProps<SVGSVGElement>) {
  return (
    <svg
      {...props}
      viewBox="0 0 100 100"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
      role="img"
      preserveAspectRatio="xMidYMid meet"
    >
      <path
        d="M50 37.45c-6.89 0-12.55 5.66-12.55 12.549c0 6.89 5.66 12.55 12.55 12.55c6.655 0 12.112-5.294 12.48-11.862a3.5 3.5 0 0 0 .07-.688a3.5 3.5 0 0 0-.07-.691C62.11 42.74 56.653 37.45 50 37.45zm0 7c3.107 0 5.55 2.442 5.55 5.549s-2.443 5.55-5.55 5.55c-3.107 0-5.55-2.443-5.55-5.55c0-3.107 2.443-5.549 5.55-5.549z"
        fill="#000000"
      ></path>
    </svg>
  );
}
function PolygonIcon(props: HTMLProps<SVGSVGElement>) {
  return (
    <svg
      {...props}
      viewBox="0 0 100 100"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
      role="img"
      preserveAspectRatio="xMidYMid meet"
    >
      <path
        d="M32.5 10.95c-6.89 0-12.55 5.66-12.55 12.55c0 4.02 1.935 7.613 4.91 9.916L14.815 54.172a12.354 12.354 0 0 0-2.316-.223C5.61 53.95-.05 59.61-.05 66.5c0 6.89 5.66 12.55 12.55 12.55c5.13 0 9.54-3.151 11.463-7.603l51.277 7.71c1.232 5.629 6.281 9.894 12.26 9.894c6.656 0 12.114-5.297 12.48-11.867a3.5 3.5 0 0 0 .07-.684a3.5 3.5 0 0 0-.071-.7c-.375-6.562-5.829-11.85-12.479-11.85c-.134 0-.264.015-.396.019L80.242 43.05c3.275-2.127 5.509-5.746 5.738-9.867a3.5 3.5 0 0 0 .07-.684a3.5 3.5 0 0 0-.071-.7c-.375-6.562-5.829-11.85-12.479-11.85c-5.062 0-9.452 3.06-11.43 7.415l-17.082-4.517a3.5 3.5 0 0 0-.01-.047c-.374-6.563-5.828-11.852-12.478-11.852zm0 7c3.107 0 5.55 2.443 5.55 5.55c0 3.107-2.443 5.55-5.55 5.55c-3.107 0-5.55-2.443-5.55-5.55c0-3.107 2.443-5.55 5.55-5.55zm41 9c3.107 0 5.55 2.443 5.55 5.55c0 3.107-2.443 5.55-5.55 5.55c-3.107 0-5.55-2.443-5.55-5.55c0-3.107 2.443-5.55 5.55-5.55zm-30.137 2.708l17.739 4.69C62.007 40.37 67.239 45.05 73.5 45.05l.033-.002l6.92 21.092a12.688 12.688 0 0 0-4.705 6.015l-50.916-7.654a12.611 12.611 0 0 0-3.787-7.13l10.342-21.378c.368.033.737.057 1.113.057c4.652 0 8.71-2.592 10.863-6.393zM12.5 60.95c3.107 0 5.55 2.444 5.55 5.551s-2.443 5.55-5.55 5.55c-3.107 0-5.55-2.443-5.55-5.55c0-3.107 2.443-5.55 5.55-5.55zm75 10c3.107 0 5.55 2.444 5.55 5.551s-2.443 5.55-5.55 5.55c-3.107 0-5.55-2.443-5.55-5.55c0-3.107 2.443-5.55 5.55-5.55z"
        fill="#000000"
      ></path>
    </svg>
  );
}
function TimeIntervalIcon(props: HTMLProps<SVGSVGElement>) {
  return (
    <svg
      {...props}
      viewBox="0 0 24 24"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      transform="rotate(90)"
    >
      <g id="SVGRepo_bgCarrier" strokeWidth="0"></g>
      <g
        id="SVGRepo_tracerCarrier"
        strokeLinecap="round"
        strokeLinejoin="round"
      ></g>
      <g id="SVGRepo_iconCarrier">
        {" "}
        <path
          d="M12 18L12 6M12 18L9 16M12 18L15 16M12 6L9 8M12 6L15 8M21 3H3M21 21H3"
          stroke="currentColor"
          strokeWidth="1.5"
          strokeLinecap="round"
          strokeLinejoin="round"
        ></path>{" "}
      </g>
    </svg>
  );
}
function TimeStampIcon(props: HTMLProps<SVGSVGElement>) {
  return (
    <svg
      {...props}
      stroke="currentColor"
      viewBox="0 0 24 24"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
    >
      <g id="SVGRepo_bgCarrier" strokeWidth="0"></g>
      <g
        id="SVGRepo_tracerCarrier"
        strokeLinecap="round"
        strokeLinejoin="round"
      ></g>
      <g id="SVGRepo_iconCarrier">
        {" "}
        <g id="Interface / Line_Xl">
          {" "}
          <path
            id="Vector"
            d="M12 21V3"
            stroke="currentColor"
            strokeWidth="1.5"
            strokeLinecap="round"
            strokeLinejoin="round"
          ></path>{" "}
        </g>{" "}
      </g>
    </svg>
  );
}

function LineStringIcon(props: HTMLProps<SVGSVGElement>) {
  return (
    <svg
      {...props}
      viewBox="0 0 24 24"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
    >
      <g id="Edit / Path">
        <path
          id="Vector"
          d="M8.12132 15.8787C7.57843 15.3358 6.82843 15 6 15C4.34315 15 3 16.3431 3 18C3 19.6569 4.34315 21 6 21C7.65685 21 9 19.6569 9 18C9 17.1716 8.66421 16.4216 8.12132 15.8787ZM8.12132 15.8787L15.8787 8.12132M15.8787 8.12132C16.4216 8.66421 17.1716 9 18 9C19.6569 9 21 7.65685 21 6C21 4.34315 19.6569 3 18 3C16.3431 3 15 4.34315 15 6C15 6.82843 15.3358 7.57843 15.8787 8.12132ZM15.8787 8.12132L15.8828 8.11719"
          stroke="currentColor"
          stroke-width="1.5"
          stroke-linecap="round"
          stroke-linejoin="round"
        />
      </g>
    </svg>
  );
}

export {
  AdjustmentsVerticalIcon as SpectrogramSettingsIcon,
  ArchiveBoxIcon as DatasetIcon,
  ArrowDownOnSquareIcon as DownloadIcon,
  ArrowTopRightOnSquareIcon as GoToIcon,
  ArrowPathIcon as RefreshIcon,
  ArrowsUpDownIcon as SortIcon,
  ArrowPathRoundedSquareIcon as LoopIcon,
  ArrowRightEndOnRectangleIcon as LogOutIcon,
  ArrowLeftIcon as PreviousIcon,
  ArrowRightIcon as NextIcon,
  ArrowUpOnSquareIcon as UploadIcon,
  ArrowUturnLeftIcon as BackIcon,
  ArrowsPointingOutIcon as TimeExpansionIcon,
  Bars2Icon as ChannelsIcon,
  BellAlertIcon as IssuesIcon,
  BoltIcon as SpeedIcon,
  BoundingBoxIcon,
  CalendarDaysIcon as DateIcon,
  CalendarIcon,
  ChartBarSquareIcon as SpectrogramIcon,
  ChatBubbleBottomCenterTextIcon as NoteIcon,
  ChatBubbleLeftRightIcon as NotesIcon,
  CheckCircleIcon as CompleteIcon,
  CheckIcon,
  ChevronLeftIcon as FirstIcon,
  ChevronRightIcon as LastIcon,
  ChevronUpDownIcon as ExpandIcon,
  ClipboardDocumentCheckIcon as EvaluationIcon,
  ClipboardDocumentListIcon as TasksIcon,
  ClockIcon as TimeIcon,
  Cog8ToothIcon as SettingsIcon,
  CursorArrowRaysIcon as SelectIcon,
  DocumentDuplicateIcon as RecordingsIcon,
  DocumentIcon as RecordingIcon,
  DocumentMagnifyingGlassIcon as ExplorationIcon,
  DocumentPlusIcon as NewRecordingIcon,
  EllipsisHorizontalIcon as SampleRateIcon,
  ExclamationTriangleIcon as WarningIcon,
  EyeIcon as NeedsReviewIcon,
  FaceFrownIcon as SadIcon,
  FlagIcon as IssueIcon,
  FolderPlusIcon as AddRecordingIcon,
  FunnelIcon as FilterIcon,
  GlobeAmericasIcon as LongitudeIcon,
  GlobeAsiaAustraliaIcon as MapIcon,
  GlobeEuropeAfricaIcon as LatitudeIcon,
  HandRaisedIcon as DragIcon,
  HomeIcon,
  InboxIcon as MessagesIcon,
  LinkIcon,
  ListBulletIcon as ListIcon,
  MagnifyingGlassIcon as SearchIcon,
  MagnifyingGlassPlusIcon as ZoomIcon,
  MapPinIcon as LocationIcon,
  PauseIcon,
  PencilIcon as EditIcon,
  PencilSquareIcon as AnnotationProjectIcon,
  PlayIcon,
  PlusIcon as AddIcon,
  PointIcon,
  PolygonIcon,
  PresentationChartLineIcon as PlotIcon,
  RectangleStackIcon as DatasetsIcon,
  RectangleStackIcon as MissingTaskIcon,
  ShieldCheckIcon as VerifiedIcon,
  SignalIcon as SoundEventIcon,
  SpeakerWaveIcon as AudioIcon,
  SpeakerWaveIcon as VolumeIcon,
  Square2StackIcon as ClipsIcon,
  Squares2X2Icon as GalleryIcon,
  SquaresPlusIcon as NewAnnotationIcon,
  SwatchIcon as TagsIcon,
  TagIcon,
  TimeIntervalIcon,
  TimeStampIcon,
  TrashIcon as DeleteIcon,
  UserIcon,
  WhombatIcon,
  WrenchIcon as MissingIcon,
  XMarkIcon as CloseIcon,
  CpuChipIcon as ModelIcon,
  AcademicCapIcon as TrainIcon,
  ArrowTrendingUpIcon as ScoreIcon,
  UserGroupIcon as UsersIcon,
  PuzzlePieceIcon as PluginIcon,
  PuzzlePieceIcon as PredictionTypeIcon,
  NoSymbolIcon as NoIcon,
  SunIcon,
  LineStringIcon,
  WrenchScrewdriverIcon as ToolsIcon,
  TrophyIcon,
  QuestionMarkCircleIcon as HelpIcon,
  BarsArrowDownIcon as DescendingIcon,
  BarsArrowUpIcon as AscendingIcon,
  InformationCircleIcon as InfoIcon,
};
