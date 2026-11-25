import pandas as pd
import matplotlib as mpl
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import os
import textwrap

data = pd.read_csv("music_consumption_survey_results.csv")
data.drop("Timestamp", axis="columns", inplace=True)

output_dir = "charts"
os.makedirs(output_dir, exist_ok=True)

# The thesis includes the survey charts at the full text width, which is about 5 inches.
# Drawing them at this width keeps the font sizes below at their real size in print.
PRINT_WIDTH = 361.35 / 72.27
# A bar label longer than this many characters wraps to a second line.
LABEL_WIDTH = 26


def wrap_text(text, width=40):
    return "\n".join(textwrap.wrap(str(text), width))


def social_features_by_sharing(d):
    """
    Shows the answers to the social features question for groups of respondents
    with different sharing habits, so the thesis can compare them in one figure.
    Only respondents who answered the social features question are counted. The
    one custom answer close to "would not use" is counted as "would not use".
    """
    answers = d["social features use"].replace(
        {"I wouldn't almost use these features": "I wouldn't use these features"}
    )
    answered = answers.notna()
    method = d["share method"]
    sends_links = method.fillna("").str.contains("sending links from streaming platforms")
    weekly = d["share freq"].isin(["Very often; every week or so", "Almost every day"])
    monthly = d["share freq"] == "Often; a couple of times a month"

    groups = [
        ("All respondents", answered),
        (None, None),
        ("Send links through messaging apps", answered & sends_links),
        ("Do not send links", answered & method.notna() & ~sends_links),
        (None, None),
        ("Share weekly or more often", answered & weekly),
        ("Share a couple of times a month", answered & monthly),
        ("Share less often", answered & ~weekly & ~monthly),
    ]
    levels = [
        ("I would use these features often", "Would use often", "#184f95", "white"),
        ("I would use these features rarely", "Would use rarely", "#3987e5", "#0b0b0b"),
        ("I wouldn't use these features", "Would not use", "#86b6ef", "#0b0b0b"),
    ]

    with mpl.rc_context(
        {"font.weight": "normal", "axes.labelweight": "normal", "font.size": 8}
    ):
        fig, ax = plt.subplots(figsize=(PRINT_WIDTH, 2.1), layout="constrained")
        y = 0
        ticks, tick_labels = [], []
        for label, mask in groups:
            if label is None:
                y += 0.5
                continue
            counts = answers[mask].value_counts()
            total = counts.sum()
            left = 0.0
            for answer, _, color, text_color in levels:
                share = counts.get(answer, 0) / total
                ax.barh(y, share, left=left, height=0.7, color=color,
                        edgecolor="white", linewidth=1.5)
                if share >= 0.1:
                    ax.text(left + share / 2, y, f"{share * 100:.0f}%",
                            ha="center", va="center", color=text_color, fontsize=7.5)
                left += share
            ticks.append(y)
            tick_labels.append(f"{label} ({total})")
            y += 1

        ax.set_yticks(ticks)
        ax.set_yticklabels(tick_labels)
        ax.invert_yaxis()
        ax.set_xlim(0, 1)
        ax.xaxis.set_major_formatter(mtick.PercentFormatter(xmax=1))
        ax.set_xticks([0, 0.25, 0.5, 0.75, 1])
        ax.tick_params(axis="both", length=0, colors="#52514e")
        for spine in ax.spines.values():
            spine.set_visible(False)

        handles = [mpl.patches.Patch(color=color) for _, _, color, _ in levels]
        fig.legend(handles, [name for _, name, _, _ in levels], ncol=3,
                   loc="outside upper center", frameon=False,
                   handlelength=1, columnspacing=1.2)

        plt.savefig(os.path.join(output_dir, "social_features_by_sharing.png"), dpi=300)
        plt.close()


def survey_respondents(d):
    """
    Shows the age and the streaming use of the respondents, in the same style as the
    other survey charts, so the text does not have to list the counts.
    """
    age = d["age"]
    consumption = d["constumption method"]

    rows = [
        ("18 to 30 years old", 1, age.notna(), age == "18-30 years old"),
        ("Listen through streaming services", 2, consumption.notna(),
         consumption.fillna("").str.contains("Streaming platforms")),
    ]
    share_bars(rows, "survey_respondents.png")


def survey_services(d):
    """
    Shows how many respondents use each of the six services that the thesis reviews,
    so the figure also shows why these six were chosen.
    """
    services = d["streaming platform"]

    rows = [
        (service.replace("Youtube", "YouTube"), 14, services.notna(),
         services.fillna("").str.contains(service, regex=False))
        for service in ["Spotify", "Yandex Music", "VK Music", "Apple Music",
                        "Youtube Music", "SoundCloud"]
    ]
    share_bars(rows, "survey_services.png")


def survey_sharing(d):
    """
    Shows how the respondents share and find music, one bar for each answer that the
    later decisions in the thesis use. Each bar counts only the respondents who
    answered that question, because the questions have different numbers of answers.
    """
    share_freq = d["share freq"]
    method = d["share method"]
    discovery = d["discovery methods"]

    rows = [
        ("Share at least a couple of times a month", 12, share_freq.notna(),
         share_freq.isin(["Often; a couple of times a month",
                          "Very often; every week or so", "Almost every day"])),
        ("Share music in person", 13, method.notna(),
         method.fillna("").str.contains("Offline")),
        ("Send links through messaging apps", 13, method.notna(),
         method.fillna("").str.contains("sending links from streaming platforms")),
        ("Find new music through people they know", 7, discovery.notna(),
         discovery.fillna("").str.contains("From people I know")),
    ]
    share_bars(rows, "survey_sharing.png")


def survey_taste(d):
    """
    Shows whether the respondents know people with similar taste and whether they
    want to connect with such people, in the same style as survey_sharing.
    """
    taste = d["similar music taste"]
    connect = d["connect with others"]

    rows = [
        ("Do not know many people with similar taste", 8, taste.notna(), taste == "No"),
        ("Want to connect by taste or influence others", 9, connect.notna(),
         connect == "Yes"),
    ]
    share_bars(rows, "survey_taste.png")


def share_bars(rows, filename):
    """
    Draws one bar per row with the share, the count, and the question number. Each
    row is (label, question, answered, chosen), where answered and chosen are
    boolean Series over the respondents. The figure is drawn at its printed width,
    so the text prints at its real size. The bars start and end at the same place
    in every figure, so the same share has the same length in all of them.
    """
    labels = [wrap_text(label, LABEL_WIDTH) for label, *_ in rows]
    # Rows with a label on two lines need more room, and all rows of one figure
    # keep the same height so that the bars look the same.
    row_height = 0.34 if any("\n" in label for label in labels) else 0.22
    bar_height = 0.15 / row_height
    # Widths in inches of the label column on the left and of the count and
    # question columns on the right.
    label_column, number_columns, padding = 1.6, 1.42, 0.05
    height = row_height * len(rows) + 2 * padding

    with mpl.rc_context(
        {"font.weight": "normal", "axes.labelweight": "normal", "font.size": 8}
    ):
        fig = plt.figure(figsize=(PRINT_WIDTH, height))
        ax = fig.add_axes((
            label_column / PRINT_WIDTH,
            padding / height,
            (PRINT_WIDTH - label_column - number_columns) / PRINT_WIDTH,
            row_height * len(rows) / height,
        ))
        for y, (_, question, answered, chosen) in enumerate(rows):
            total = answered.sum()
            count = (answered & chosen).sum()
            share = count / total
            ax.barh(y, 1, height=bar_height, color="#dbe8f9")
            ax.barh(y, share, height=bar_height, color="#184f95")
            ax.text(share - 0.02, y, f"{share * 100:.0f}%", ha="right", va="center",
                    color="white", fontsize=7.5)
            ax.annotate(f"{count} of {total}", (1, y), xycoords=("axes fraction", "data"),
                        xytext=(6, 0), textcoords="offset points", ha="left",
                        va="center", color="#0b0b0b", fontsize=7.5)
            ax.annotate(f"Question {question}", (1, y), xycoords=("axes fraction", "data"),
                        xytext=(54, 0), textcoords="offset points", ha="left",
                        va="center", color="#52514e", fontsize=7.5)

        ax.set_yticks(range(len(rows)))
        ax.set_yticklabels(labels)
        ax.set_ylim(len(rows) - 0.5, -0.5)
        ax.set_xlim(0, 1)
        ax.set_xticks([])
        ax.tick_params(axis="y", length=0, colors="#52514e")
        for spine in ax.spines.values():
            spine.set_visible(False)

        plt.savefig(os.path.join(output_dir, filename), dpi=300)
        plt.close()


social_features_by_sharing(data)
survey_respondents(data)
survey_services(data)
survey_sharing(data)
survey_taste(data)
