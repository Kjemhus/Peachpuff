import dayjs from "dayjs";
import relativeTime from "dayjs/plugin/relativeTime.js";

dayjs.extend(relativeTime);

window.formatTimeSince = function(dateStr) {
    return dayjs(dateStr).fromNow();
}