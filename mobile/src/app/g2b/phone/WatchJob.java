package app.g2b.phone;

import android.app.job.JobParameters;
import android.app.job.JobService;
import java.io.IOException;

/** One look every 15 minutes, the shortest time Android allows an app that is closed. */
public class WatchJob extends JobService {
    @Override
    public boolean onStartJob(JobParameters j) {
        new Thread(() -> {
            try {
                Watch.check(getApplicationContext(), true);
            } catch (IOException e) {
                // the server is not reachable from here now; the next look comes by itself
            }
            jobFinished(j, false);
        }).start();
        return true;
    }

    @Override
    public boolean onStopJob(JobParameters j) {
        return false;
    }
}
