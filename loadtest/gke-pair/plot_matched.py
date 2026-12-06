"""Summarize the ten matched GKE blocks and draw the presentation charts."""
import argparse
import csv
import gzip
import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from statistics import mean, median

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import StrMethodFormatter

from summarize import summarize


MODES = ("zone2", "zonehpa", "zone6")
LABELS = ("Fixed 2", "Autoscaling 2–6", "6 ready at opening")
COLORS = ("#526b88", "#bb5e2d", "#19776d")
CUTOFF = 60_000


def stage_at_cutoff(row):
    if row["page_at"] >= CUTOFF:
        return "arrival_after_cutoff"
    if row["page_at"] + row["page_ms"] >= CUTOFF:
        return "waiting_for_page"
    if not row.get("page_ok"):
        return "page_failed"
    if row["add_at"] >= CUTOFF:
        return "choosing_courses"
    if row.get("completed_at", row["add_at"] + row["add_ms"]) >= CUTOFF:
        return "waiting_for_add"
    if "outcomes" not in row:
        return "add_failed"
    if "ADDED" not in row["outcomes"]:
        return "all_choices_rejected"
    return "saw_seat"


def read_run(directory, nodes, position):
    report = summarize(directory)
    audit = json.loads((directory / "drained.json").read_text())
    placement = json.loads((directory / "placement.json").read_text())
    assert all(p["node"] == nodes[p["group"]] for p in placement.values())
    assert audit["outbox_pending"] == 0 and audit["confirmed"] == report["database"]["confirmed"]
    with gzip.open(directory / "students.jsonl.gz", "rt") as f:
        students = [json.loads(line) for line in f]
    stages = Counter(stage_at_cutoff(row) for row in students)
    assert sum(stages.values()) == 10000 and stages["saw_seat"] == report["students_observing_seat_by_60s"]
    with (directory / "replicas.csv").open() as f:
        replicas = list(csv.DictReader(f))
    earliest = min(int(r["ready"]) for r in replicas if 0 <= float(r["seconds_from_open"]) < 60)
    clears = [r["completed_at"]-r["page_at"] for r in students if "outcomes" in r]
    record = dict(
        block=int(directory.parent.name.split("-")[-1]), position=position,
        mode=directory.name, early=stages["saw_seat"], final=audit["students_with_seat"],
        courses=audit["confirmed"], pages_ok=report["pages_ok"], page_errors=report["page_failures"],
        add_errors=report["add_failures"], all_rejected=report["students_observing_only_rejections"],
        min_ready_first_60s=earliest, extra_ready_s=report["first_extra_ready_s"],
        median_ms=median(clears) if clears else None, p95_ms=report["student_success_p95_ms"],
        page_p95_ms=report["page_success_p95_ms"], add_p95_ms=report["add_success_p95_ms"],
    )
    record["pages_received_by_10s"] = sum(row.get("page_ok",False) and row["page_at"]+row["page_ms"]<10_000 for row in students)
    record["pages_timed_out"] = sum(v for k,v in report["page_failure_causes"].items() if "Timeout" in k)
    record["add_timed_out"] = sum(v for k,v in report["add_failure_causes"].items() if "Timeout" in k)
    record["saw_seat_at_end"] = report["students_observing_seat"]
    record["db_seat_without_client_confirmation"] = record["final"] - record["saw_seat_at_end"]
    assert 0 <= record["db_seat_without_client_confirmation"] <= record["add_errors"]
    assert (record["page_errors"] + record["add_errors"] + record["all_rejected"]
            - record["db_seat_without_client_confirmation"]) == 10000 - record["final"]
    record["zero_ready_samples"] = sum(float(r["seconds_from_open"])>=0 and int(r["ready"])==0 for r in replicas)
    record["first_scale_request_s"] = report["first_scale_request_s"]
    record["peak_ready"] = report["peak_ready_pods"]
    for stage in ("arrival_after_cutoff","waiting_for_page","page_failed","choosing_courses",
                  "waiting_for_add","add_failed","all_choices_rejected"):
        record["at60_"+stage] = stages[stage]
    epoch = int((directory/"epoch.txt").read_text())
    record["opened_at_epoch"] = epoch
    with (directory/"resources.csv").open() as f:
        cpu = [r for r in csv.DictReader(f)
               if r["metric"] == "kubernetes.io/container/cpu/core_usage_time"
               and abs(datetime.fromisoformat(r["utc"]).timestamp() - epoch - 60) < .01]
    for initial, group in ((True, "initial"), (False, "new")):
        points = [float(r["value"]) for r in cpu if placement[r["resource"]]["initial"] == initial]
        record[group+"_app_pods_with_cpu_sample"] = len(points)
        record[group+"_app_cpu_cores_first_minute"] = sum(points) if points else None
    if (directory/"postgres.csv").exists():
        with (directory/"postgres.csv").open() as f:
            db = [r for r in csv.DictReader(f) if epoch <= float(r["epoch"]) < epoch+60]
        record["db_samples_first_minute"]=len(db)
        for field in ("active","lock_wait","io_wait","idle_txn"):
            record["db_max_"+field] = max((int(r[field]) for r in db),default=None)
    if (directory/"nodes-and-disk.csv").exists():
        with (directory/"nodes-and-disk.csv").open() as f:
            samples = [r for r in csv.DictReader(f) if 0 < float(r["seconds_from_open"]) <= 60]
        for role in ("app","load-a","load-b","postgres"):
            values=[float(r["value"]) for r in samples if r["role"]==role]
            if role=="postgres":
                record["db_disk_ms_sample"]=mean(values)/1000 if values else None
            else:
                record[role+"_node_cpu_pct_sample"]=mean(values)*100 if values else None
    return record


def write_csv(path, rows):
    columns = list(dict.fromkeys(name for row in rows for name in row))
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def export(fig, path):
    for suffix in (".pdf", ".png"):
        fig.savefig(path.with_suffix(suffix), dpi=180, bbox_inches="tight", pad_inches=.22)
    plt.close(fig)


def charts(root, runs):
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.8), layout="constrained")
    fig.suptitle("How many students got at least one course?", fontsize=20, weight="bold", ha="left", x=.03)
    for ax, field, title in zip(axes, ("early", "final"),
            ("Confirmation on screen within 60 seconds", "Confirmed in PostgreSQL by the end")):
        for i, (mode, color) in enumerate(zip(MODES,COLORS)):
            values = [r[field] for r in runs if r["mode"]==mode]
            ax.vlines(i,min(values),max(values),color=color,lw=2,alpha=.75)
            for j,v in enumerate(values):
                ax.scatter(i+(j-4.5)*.037,v,facecolor="white",edgecolor=color,s=33,zorder=3)
            ax.scatter(i,mean(values),marker="D",c=color,s=65,zorder=4)
            ax.annotate(f"{mean(values):,.0f}",(i,mean(values)),xytext=(0,11),textcoords="offset points",
                        ha="center",size=11,weight="bold",color=color,bbox=dict(fc="white",ec="none",alpha=.83,pad=1))
        ax.set_title(title,fontsize=13,loc="left",pad=12)
        ax.set_xticks(range(3),LABELS)
        ax.set_xlim(-.45,2.45)
        ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
        ax.grid(axis="y",alpha=.22)
        ax.spines[["top","right"]].set_visible(False)
        ax.set_ylabel("Distinct students")
    fig.supxlabel("Each circle is one 10,000-student run. Diamonds mark the mean. Lines span the observed minimum and maximum.\n"
                  "Same application and load-generator nodes in all 10 blocks. Block 10 resumed after an overnight interruption.",size=10)
    export(fig,root/"comparison")

    fig,axes=plt.subplots(3,1,figsize=(11,9),layout="constrained")
    fig.suptitle("Did autoscaling finish ahead of six ready pods?",fontsize=19,weight="bold")
    for ax,field,label in zip(axes,("early","final"),("By 60 seconds","By end of run")):
        auto=[r[field] for r in runs if r["mode"]=="zonehpa"]
        warm=[r[field] for r in runs if r["mode"]=="zone6"]
        diffs=[a-b for a,b in zip(auto,warm)]
        ax.bar(range(1,11),diffs,color=[COLORS[1] if d>0 else COLORS[2] for d in diffs])
        ax.axhline(0,lw=.8,color="#334350")
        ax.axhline(mean(diffs),ls="--",lw=1.5,color="#536471",label=f"Mean difference {mean(diffs):+,.1f}")
        ax.set_title(label,loc="left",weight="bold",size=12)
        ax.set_ylabel("Student difference")
        ax.legend(frameon=False)
        ax.grid(axis="y",alpha=.15)
        ax.spines[["top","right"]].set_visible(False)
    axes[0].set_xticks(range(1,11))
    axes[1].set_xticks(range(1,11))
    axes[1].set_xlabel("Matched block")
    pod_ax=axes[2]
    for block in range(1,11):
        with (root/f"block-{block:02d}"/"zonehpa"/"replicas.csv").open() as f:
            samples=list(csv.DictReader(f))
        pod_ax.step([float(r["seconds_from_open"]) for r in samples],[int(r["ready"]) for r in samples],
                    where="post",lw=1.3,alpha=.42,color=COLORS[1])
    pod_ax.axvspan(0,60,alpha=.12,color=COLORS[0])
    pod_ax.axvline(60,color="#526579",ls=":",lw=1)
    pod_ax.set(xlim=(0,160),ylim=(-.3,6.5),yticks=[0,2,4,6],ylabel="Ready pods",xlabel="Seconds after opening")
    pod_ax.set_title("Ready pods during each autoscaling run",loc="left",size=12,weight="bold")
    pod_ax.spines[["top","right"]].set_visible(False)
    fig.supxlabel("Positive differences favor autoscaling. Shading marks the 60-second arrival window.\n"
                  "In block 10 the fixed-2 run preceded an overnight pause. The autoscaling and fixed-6 runs followed the pause.",fontsize=10)
    export(fig,root/"paired-difference")


def plot_extremes(root, runs):
    fig,ax=plt.subplots(figsize=(12,6),layout="constrained")
    selected=[]
    ticks=[]
    for mode,label in zip(MODES,LABELS):
        group=[r for r in runs if r["mode"]==mode]
        for tag,select in (("best",max),("worst",min)):
            row=select(group,key=lambda r:r["early"])
            selected.append(row)
            ticks.append(f"{label} · {tag} (block {row['block']})")
    measures=[
        ("Saw a successful add","#167a69",lambda r:r["early"]),
        ("Waiting for the page","#5a7595",lambda r:r["at60_waiting_for_page"]),
        ("Entering choices","#cbd9e6",lambda r:r["at60_choosing_courses"]),
        ("Waiting for Add","#d6924c",lambda r:r["at60_waiting_for_add"]),
        ("Only rejections","#904c68",lambda r:r["at60_all_choices_rejected"]),
        ("Failed or arrived later","#61565c",lambda r:r["at60_page_failed"]+r["at60_add_failed"]+r["at60_arrival_after_cutoff"]),
    ]
    left=[0]*len(selected)
    for label,color,count in measures:
        values=[count(r) for r in selected]
        ax.barh(ticks,values,left=left,color=color,label=label,height=.65)
        left=[a+b for a,b in zip(left,values)]
    assert left==[10000]*len(selected)
    for i,row in enumerate(selected):
        ax.text(row["early"]/2,i,f'{row["early"]:,}',ha="center",va="center",color="white",weight="bold")
    ax.invert_yaxis()
    ax.set_xlim(0,10000)
    ax.xaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    ax.set_xlabel("Distinct students")
    fig.suptitle("Where were students at the 60-second cutoff?",size=19,weight="bold")
    ax.set_title("Best and worst runs ranked by the number of students who saw at least one successful add",loc="left",size=12)
    ax.legend(loc="upper center",bbox_to_anchor=(.5,-.12),ncol=3,frameon=False,fontsize=10)
    ax.spines[["top","right","left"]].set_visible(False)
    export(fig,root/"first-minute-extremes")


def main(root):
    order=json.loads((root/"order.json").read_text())
    nodes=json.loads((root/"nodes.json").read_text())
    runs=[read_run(root/f"block-{b:02d}"/mode,nodes,pos)
          for b,modes in enumerate(order,1) for pos,mode in enumerate(modes,1)]
    assert len(runs)==30 and all(sum(r["mode"]==m for r in runs)==10 for m in MODES)
    write_csv(root/"runs.csv",runs)
    summaries=[]
    for mode in MODES:
        group=[r for r in runs if r["mode"]==mode]
        for metric in ("early","final","courses","p95_ms"):
            vals=[r[metric] for r in group]
            summaries.append(dict(mode=mode,metric=metric,mean=mean(vals),median=median(vals),
                                  minimum=min(vals),maximum=max(vals),
                                  minimum_blocks=",".join(str(r["block"]) for r in group if r[metric]==min(vals)),
                                  maximum_blocks=",".join(str(r["block"]) for r in group if r[metric]==max(vals))))
    write_csv(root/"summary.csv",summaries)
    by_block={(r["block"],r["mode"]):r for r in runs}
    paired=[]
    for b in range(1,11):
        auto, six = (by_block[b,m] for m in ("zonehpa","zone6"))
        paired.append({"block":b, **{key:auto[key]-six[key] for key in
                                     ("early","final","courses","p95_ms")}})
    write_csv(root/"paired-differences.csv",paired)
    extremes=[]
    for mode in MODES:
        group=[r for r in runs if r["mode"]==mode]
        for metric in ("early","final"):
            for tag, select in (("best",max),("worst",min)):
                value=select(r[metric] for r in group)
                for row in group:
                    if row[metric]==value:
                        extremes.append({"ranked_by":metric,"extreme":tag,**row})
    write_csv(root/"extremes.csv",extremes)
    charts(root,runs)
    plot_extremes(root,runs)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    main(parser.parse_args().root)
