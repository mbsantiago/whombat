# Navigating Annotation Tasks

An annotation project can hold thousands of tasks.
Going through them one after another is fine for a small project, but in a large one you will often want to open a specific task, work only on the tasks that need attention, or go through them in a different order.

This guide shows how to do that with the three buttons on the **Annotation Progress** bar: **Go to**, **Filter** and **Sort**.
It assumes you know how to open the annotation interface and move between tasks with the arrow buttons and the ++n++ and ++p++ shortcuts, which are described in [Creating Annotation Projects](../annotation_projects.md#navigating-the-annotation-tasks).

## Going to a Task

If you already know which task you want, for example because a colleague shared its ID with you, you can open it without leaving the annotation screen.

Click **Go to** on the bar.
The pop-up has a field at the top where you can paste an ID.
Choose what the ID refers to in the small menu on the left of the field:

* **Task**: the ID shown by the **Current** button.
* **Clip**: the ID of the clip annotation of a task.
* **Event**: the ID of a single sound event annotation.

Paste the ID, then press ++enter++ or click the arrow button on the right of the field.
If you have active filters and the task you open does not match them, Whombat still opens the task, but your filters and the list of tasks you can navigate do not change.
A notification tells you when this happens.
Pressing ++n++ or ++p++ then moves you into the filtered list.

### The Task Map

Below the ID field, the pop-up shows a map of all the tasks, which is a quick way to find pending tasks or revisit tasks with issues.

* The map displays all tasks as circular buttons.
* Tasks follow the order you chose with **Sort** (see [Sorting Tasks](#sorting-tasks)).
* Button colors indicate task status.
* Hover over a task to view additional details.
* Click a task to navigate directly to it.

![Annotation Task Map](../../assets/img/annotation_task_map.png)

## Filtering Tasks

Use the **Filter** menu to focus on a specific subset of annotation tasks.
Filtering is especially useful for collaborative workflows, as it allows tasks to be distributed based on specific criteria.
For example:

* One annotator may work only on tasks associated with recordings tagged "Country: Mexico".
* Another annotator may focus on tasks tagged "Country: Costa Rica".
* A reviewer may look only at tasks with issues, or at recordings made at night.

Click **Filter** to open the menu just below the button.
The button shows how many filters are in use, and the menu shows each of them as a small tag, called a chip, such as **Completed: No**.

* Click **Add filter** to choose a new filter from the list, then set its value.
* Click a chip to change the value of that filter.
* Click the ✕ on a chip to remove that filter.
* Click outside the menu, or press ++esc++, to close it.

When you use several filters, a task has to match all of them to be kept.
Each filter can be used once, and a filter already in use no longer appears in the **Add filter** list.
The filters also apply to ++n++ and ++p++, so you move only through the matching tasks, and the progress bar shows progress for those tasks only.
Remove the filters to see all tasks again.

The **Add filter** list groups the filters into three sections: task status, tags, and recording.

### Task Status

These filters look at the status of the task.
For each one you choose **Yes** or **No**.

* **Completed**: whether the task was marked as completed.
* **Has issues**: whether the task was marked as having issues that need review.
* **Verified**: whether the task was verified by a reviewer.

### Tags

Tags can be attached at three levels in Whombat, and there is one filter for each level.
Each filter keeps the tasks that have the tag you choose at that level.
Search for the tag and click it to apply the filter.
Each filter takes a single tag.

* **Recording tag**: a tag on the recording the clip comes from, such as "Country: Mexico".
  Every task whose clip comes from that recording matches.
* **Clip tag**: a tag you added to the whole clip while annotating it, such as "Quality: noisy".
* **Sound event tag**: a tag on one of the sound events annotated in the clip, such as "Species: Myotis lucifugus".
  A task matches if at least one of its sound events has the tag.

### Recording

These filters look at when the recording was made, or where it is stored.

* **Recording date**: the days the recording was made, as a range.
  Pick **Last 7 days**, **Last 30 days** or **Last year**, or type the dates, or click the calendar icon to choose them.
  You can leave either end empty to filter only from or until a date.
  Both ends are included.
* **Time of day**: the hours the recording was made, as a range.
  Pick **Dawn** (04:00–08:00), **Daytime** (06:00–18:00), **Dusk** (16:00–20:00) or **Night** (18:00–06:00), or type the times.
  If the start is later than the end, the range goes past midnight: 22:00 to 04:00 keeps recordings made between 22:00 and midnight, and between midnight and 04:00.
  You can leave either end empty, and both ends are included.
* **Recording path**: keeps the tasks whose recording path contains your text, ignoring upper and lower case.
  Press ++enter++ or click the arrow button to apply it, so the list does not change while you are still typing.

!!! tip "Combine the date and time filters"

    The date and the time of day are separate filters.
    To find recordings made at night in October, use **Recording date** for October and **Time of day** set to **Night**.

## Sorting Tasks

By default, tasks are shown from the newest to the oldest by the date they were added to the project.
Use the **Sort** menu to change this, for example to work through the recordings in the order they were made.

Click **Sort** to open the menu just below the button, and choose how to order the tasks:

* **Creation date**: when the task was added to the project.
* **Completion date**: when the task was marked as completed.
  Tasks that are not finished yet go last.
* **Recording date**: the date and time the recording was made.
  Recordings without a date go last.
* **Random**: a shuffled order that stays the same until you click **Reshuffle**.
  It is useful to review a sample of tasks without any bias from the order in which they were added.

For the first three options, choose **Ascending** or **Descending** to reverse the order.

The order you pick is the order of the whole annotation screen: the buttons in the task map, and the tasks you reach with the arrow buttons and the ++n++ and ++p++ shortcuts.
Sorting works together with filters, so you can, for example, show only the tasks with issues, in the order the recordings were made.
