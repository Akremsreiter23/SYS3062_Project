"""Variant of main.py with a SECOND general security lane.

Same structure, parameters and arrival process as main.py. The only difference:
general passengers wait in one shared line and join whichever of the two
security lanes (10 people each, 2 minutes per person) has fewer people.
Run with:  python3 main_two_security.py
"""
import time
import math
import random
from multiprocessing import Pool

from security import security
from passenger import passenger, reset_pools
from precheck import precheck
from servicedesk import servicedesk
from airplane import airplane

START_TIME = 420 * 60
STEP = 30
REAL_SECOND_PER_MINUTE = 1
TOTAL_PASSENGERS = 180

# Arrivals: Poisson process, exponential time between arrivals, starting at START_TIME
ARRIVAL_RATE = 1 / 75    # 1 person per 75 seconds
PRECHECK_CHANCE = 0.2   # 20% of passengers are precheck, 80% general

BOARDING_START = 10 * 3600            # groups start being called at 10:00
BOARDING_CUTOFF = 10 * 3600 + 30 * 60 # 10:30 - anyone not at the gate yet is denied
NUM_GROUPS = 8
NEXT_GROUP_THRESHOLD = 5   # call the next group when the desk line has this many or fewer
GROUP_CALL_INTERVAL = 15   # seconds (0.25 min): groups are called at most this often

# Screening times are lognormal with these means and standard deviations (seconds)
PRECHECK_TIME = 60    # mean time to screen one precheck passenger (1 minute)
PRECHECK_SD = 30
SECURITY_TIME = 120   # mean time to screen one general passenger (2 minutes)
SECURITY_SD = 60
NUM_SECURITY_LANES = 2   # general security lanes, each with its own officer

SUMMARY_INTERVAL = 10 * 60   # print a summary every 10 minutes

SEEDS = [1, 2, 3, 4, 5,6,7,8,9,10]      # one trial per seed, run in parallel


def clock(t):
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return "{h:02d}:{m:02d}:{s:02d}".format(h=int(h), m=int(m), s=int(s))


def fill_lane(waiting, lane):
    while waiting and lane.has_room():
        lane.add_passenger(waiting.pop(0))


def fill_shortest_lane(waiting, lanes):
    """Move people from one shared waiting line into whichever lane has the fewest people."""
    while waiting:
        open_lanes = [lane for lane in lanes if lane.has_room()]
        if not open_lanes:
            break
        min(open_lanes, key=lambda lane: len(lane.queue)).add_passenger(waiting.pop(0))


def lognormal_time(mean, sd, rng=random):
    """Draw a lognormal time with the given mean and standard deviation (seconds)."""
    sigma2 = math.log(1 + (sd / mean) ** 2)
    mu = math.log(mean) - sigma2 / 2
    return rng.lognormvariate(mu, math.sqrt(sigma2))


def run_one(seed):
    """One trial with no printing and no real-time delay (used by the Pool)."""
    return simulate(seed, verbose=False, realtime=False)


def main():
    with Pool() as pool:
        results = pool.map(run_one, SEEDS)   # runs in parallel, one process per CPU core

    for r in results:
        print(f"Seed {r['seed']}: seated {r['seated']}, denied {r['denied']}, finished {clock(r['finish'])}")

    n = len(results)
    print(f"\nAverage of {n} trials: "
          f"seated {sum(r['seated'] for r in results) / n:.1f}, "
          f"denied {sum(r['denied'] for r in results) / n:.1f}, "
          f"finished {clock(sum(r['finish'] for r in results) / n)}")


def generate_arrival_times():
    """Draw every passenger's arrival time (in seconds), in arrival order.
    Poisson process: time between arrivals is Exponential(ARRIVAL_RATE)."""
    times = []
    t = START_TIME
    for _ in range(TOTAL_PASSENGERS):
        t += random.expovariate(ARRIVAL_RATE)
        times.append(t)
    return times


def simulate(seed=None, verbose=True, realtime=True, on_step=None):
    """Run one trial. If on_step is given, it is called after every 30s step
    as on_step(sim_time, state), where state maps each stage to the passengers in it."""
    random.seed(seed)
    reset_pools()
    # Separate random stream for screening times, so passengers (arrivals, precheck,
    # seats, groups) are identical for the same seed no matter how screening goes
    service_rng = random.Random(None if seed is None else f"service-{seed}")

    def precheck_time():
        return lognormal_time(PRECHECK_TIME, PRECHECK_SD, service_rng)

    def security_time():
        return lognormal_time(SECURITY_TIME, SECURITY_SD, service_rng)

    pre_waiting = []
    sec_waiting = []
    sec_lanes = [security() for _ in range(NUM_SECURITY_LANES)]
    pre = precheck()
    desk = servicedesk()
    plane = airplane()
    gate_area = []        # cleared security, waiting for their group to be called
    denied = []           # reached the airport but didn't make it to the gate by the cutoff
    current_group = -1    # highest group called so far (-1 = boarding not started)
    last_group_call = None  # sim_time of the last group call
    sim_time = START_TIME
    created = 0
    gate_closed = False

    def summary(title):
        not_arrived = TOTAL_PASSENGERS - created if not gate_closed else 0
        never_arrived = TOTAL_PASSENGERS - created if gate_closed else 0
        in_aisle = sum(p is not None for p in plane.aisle)
        print(f"\n===== {title} [{clock(sim_time)}] =====")
        print(f"  Not yet arrived:        {not_arrived}")
        print(f"  Precheck  - waiting:    {len(pre_waiting):3d}   in lane: {len(pre.queue)}")
        print(f"  Security  - waiting:    {len(sec_waiting):3d}   in lanes: "
              + " / ".join(str(len(lane.queue)) for lane in sec_lanes))
        print(f"  Gate area (not called): {len(gate_area)}")
        print(f"  Service desk line:      {len(desk.queue)}   (S2 {'on' if desk.s2_on else 'off'})")
        print(f"  Jet bridge:             {len(plane.jet_bridge)}")
        print(f"  In aisle:               {in_aisle}")
        print(f"  Seated:                 {len(plane.seated)}")
        print(f"  Groups called:          {current_group + 1}/{NUM_GROUPS}")
        if gate_closed:
            print(f"  Denied boarding:        {len(denied) + never_arrived}"
                  f"  ({len(denied)} still in line at {clock(BOARDING_CUTOFF)}, {never_arrived} hadn't arrived)")

    arrival_times = generate_arrival_times()

    while ((not gate_closed and created < TOTAL_PASSENGERS) or pre_waiting or sec_waiting
           or any(lane.queue for lane in sec_lanes) or pre.queue or gate_area or desk.queue or not plane.is_empty()):

        # Arrivals: anyone whose arrival time has passed joins their line
        while not gate_closed and created < TOTAL_PASSENGERS and arrival_times[created] <= sim_time:
            is_precheck = random.random() < PRECHECK_CHANCE
            p = passenger(created + 1, is_precheck, arrival_times[created])
            (pre_waiting if is_precheck else sec_waiting).append(p)
            created += 1

        # Move into lanes if there's room
        fill_lane(pre_waiting, pre)
        fill_shortest_lane(sec_waiting, sec_lanes)

        # Precheck and security: screen people for this step with lognormal times
        gate_area.extend(pre.serve(sim_time, STEP, precheck_time))
        for lane in sec_lanes:
            gate_area.extend(lane.serve(sim_time, STEP, security_time))

        # Boarding: call the next group once the service desk line is down to 5 or fewer
        # (at most one group per GROUP_CALL_INTERVAL seconds)
        if (sim_time >= BOARDING_START and current_group < NUM_GROUPS - 1
                and len(desk.queue) <= NEXT_GROUP_THRESHOLD
                and (last_group_call is None or sim_time - last_group_call >= GROUP_CALL_INTERVAL)):
            current_group += 1
            last_group_call = sim_time

        # Anyone in the gate area whose group has been called lines up at the desk
        called = [p for p in gate_area if p.group_number <= current_group]
        for p in called:
            gate_area.remove(p)
            desk.add_passenger(p)

        # Service desk: S1 always, S2 when 15+ in line, 15s per passenger each
        for p, attendant in desk.process(STEP):
            plane.add_passenger(p)

        # Airplane: aisle moves every 5s, so run 6 ticks per 30s step
        for _ in range(STEP // airplane.MOVE_TIME):
            plane.tick()

        if realtime:
            time.sleep(STEP / 60 * REAL_SECOND_PER_MINUTE)
        sim_time += STEP

        # Boarding cutoff: anyone not in the gate area / desk line / plane is denied
        if not gate_closed and sim_time >= BOARDING_CUTOFF:
            gate_closed = True
            for line in [pre_waiting, sec_waiting, pre.queue] + [lane.queue for lane in sec_lanes]:
                denied.extend(line)
                line.clear()

        if on_step is not None:
            on_step(sim_time, {
                "precheck_waiting": pre_waiting,
                "precheck_lane": pre.queue,
                "security_waiting": sec_waiting,
                "security_lane": [p for lane in sec_lanes for p in lane.queue],   # both lanes
                "security_lanes": [list(lane.queue) for lane in sec_lanes],      # per lane
                "gate_area": gate_area,
                "desk_line": desk.queue,
                "jet_bridge": plane.jet_bridge,
                "aisle": [p for p in plane.aisle if p is not None],
                "seated": plane.seated,
                "denied": denied,
                "s2_on": desk.s2_on,
                "created": created,
                "groups_called": current_group + 1,
            })

        if verbose and sim_time % SUMMARY_INTERVAL == 0:
            summary("Status")

    if verbose:
        summary("Final")

    return {
        "seed": seed,
        "seated": len(plane.seated),
        "denied": len(denied) + (TOTAL_PASSENGERS - created),
        "finish": sim_time,
    }


if __name__ == "__main__":
    main()
