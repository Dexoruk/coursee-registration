# Excluded run

`round-03-c8`: one of the four Locust workers waited 3.5 minutes for room on its node, so
Locust finished spawning users 16 seconds after the opening. 482 students tried to sign in
during the rush and failed, so only 9,518 of 10,000 students sent the page request. The
run was repeated as `round-04/c8` with smaller pod CPU requests and a longer lead time.

`round-03-fh`: Locust started users at 100 per second. The two application pods could not
serve that many sign-ins: 7,153 login-page requests failed, and only 8,300 of 10,000
students signed in and took part. The run was repeated as `round-04/fh` at 50 users per
second, the rate of the other runs.
