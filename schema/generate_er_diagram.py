"""Generate a clean Star Schema ER diagram PNG at schema/er_diagram.png."""

from pathlib import Path
import matplotlib.pyplot as plt
import matplotlib.patches as patches


def draw_entity(ax, x, y, w, h, title, fields, header_color="#1E3A5F"):
    # Card background
    rect = patches.FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.02,rounding_size=0.02",
        linewidth=1.5, edgecolor="#CBD5E1", facecolor="#FFFFFF", zorder=2
    )
    ax.add_patch(rect)

    # Header bar
    header_h = 0.055
    header = patches.FancyBboxPatch(
        (x, y + h - header_h), w, header_h,
        boxstyle="round,pad=0.02,rounding_size=0.02",
        linewidth=1.5, edgecolor=header_color, facecolor=header_color, zorder=3
    )
    ax.add_patch(header)
    ax.text(
        x + w / 2, y + h - header_h / 2, title,
        color="white", fontsize=10, fontweight="bold",
        ha="center", va="center", zorder=4, family="sans-serif"
    )

    # Fields
    start_y = y + h - header_h - 0.032
    line_step = 0.029
    for idx, (col, dtype, key_type) in enumerate(fields):
        cy = start_y - idx * line_step
        badge_color = "#DC2626" if key_type == "PK" else ("#2563EB" if key_type == "FK" else "#64748B")
        if key_type:
            ax.text(x + 0.015, cy, key_type, color=badge_color, fontsize=7.5, fontweight="bold", va="center", zorder=4)
        ax.text(x + 0.065, cy, col, color="#0F172A", fontsize=8, fontweight="medium", va="center", zorder=4)
        ax.text(x + w - 0.015, cy, dtype, color="#64748B", fontsize=7.5, ha="right", va="center", zorder=4)


def main() -> None:
    root_dir = Path(__file__).resolve().parent.parent
    out_path = root_dir / "schema" / "er_diagram.png"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    fig, ax = plt.subplots(figsize=(14, 8.5), dpi=180)
    fig.patch.set_facecolor("#F8FAFC")
    ax.set_facecolor("#F8FAFC")
    ax.set_xlim(0, 1.4)
    ax.set_ylim(0, 1.0)
    ax.axis("off")

    ax.text(
        0.7, 0.96,
        "Oracle Star Schema — Credit Card Transaction & Fraud Pattern Analysis",
        fontsize=14, fontweight="bold", color="#0F172A", ha="center", va="center"
    )
    ax.text(
        0.7, 0.925,
        "FACT_TRANSACTIONS linked to DIM_TIME, DIM_RISK_PROFILE, and DIM_INGESTION_BATCH",
        fontsize=9.5, color="#475569", ha="center", va="center"
    )

    # Dimensions on left & right
    draw_entity(
        ax, 0.04, 0.56, 0.34, 0.28, "DIM_TIME",
        [
            ("time_id", "NUMBER(10)", "PK"),
            ("tx_day", "NUMBER(5)", ""),
            ("tx_hour", "NUMBER(2)", ""),
            ("tx_minute", "NUMBER(2)", ""),
            ("time_bucket", "VARCHAR2(30)", ""),
            ("is_midnight", "NUMBER(1)", ""),
            ("is_midnight_boundary", "NUMBER(1)", ""),
        ],
        header_color="#0F4C81"
    )

    draw_entity(
        ax, 0.04, 0.14, 0.34, 0.24, "DIM_RISK_PROFILE",
        [
            ("risk_profile_id", "NUMBER(4)", "PK"),
            ("risk_level", "VARCHAR2(20)", ""),
            ("min_score", "NUMBER(6,2)", ""),
            ("max_score", "NUMBER(6,2)", ""),
            ("recommended_action", "VARCHAR2(120)", ""),
        ],
        header_color="#0F4C81"
    )

    draw_entity(
        ax, 1.00, 0.42, 0.36, 0.36, "DIM_INGESTION_BATCH",
        [
            ("batch_id", "VARCHAR2(64)", "PK"),
            ("dataset_name", "VARCHAR2(150)", ""),
            ("ingested_at", "TIMESTAMP", ""),
            ("total_raw_rows", "NUMBER(12)", ""),
            ("clean_rows", "NUMBER(12)", ""),
            ("duplicate_rows", "NUMBER(12)", ""),
            ("missing_values_count", "NUMBER(12)", ""),
            ("invalid_amounts_count", "NUMBER(12)", ""),
            ("invalid_labels_count", "NUMBER(12)", ""),
            ("quality_status", "VARCHAR2(20)", ""),
        ],
        header_color="#0F4C81"
    )

    # Central Fact Table
    draw_entity(
        ax, 0.48, 0.08, 0.42, 0.78, "FACT_TRANSACTIONS",
        [
            ("transaction_id", "NUMBER(12)", "PK"),
            ("batch_id", "VARCHAR2(64)", "FK"),
            ("time_id", "NUMBER(10)", "FK"),
            ("risk_profile_id", "NUMBER(4)", "FK"),
            ("tx_time_seconds", "NUMBER(14,2)", ""),
            ("tx_timestamp_iso", "VARCHAR2(32)", ""),
            ("amount", "NUMBER(14,2)", ""),
            ("fraud_label", "NUMBER(1)", ""),
            ("fraud_flag", "NUMBER(1)", ""),
            ("risk_score", "NUMBER(6,2)", ""),
            ("risk_level", "VARCHAR2(20)", ""),
            ("rule_high_amount", "NUMBER(1)", ""),
            ("rule_velocity", "NUMBER(1)", ""),
            ("rule_midnight", "NUMBER(1)", ""),
            ("rule_duplicate", "NUMBER(1)", ""),
            ("rule_outlier", "NUMBER(1)", ""),
            ("velocity_tx_count", "NUMBER(8)", ""),
            ("outlier_score", "NUMBER(10,4)", ""),
            ("is_duplicate_suspect", "NUMBER(1)", ""),
            ("velocity_group_key", "VARCHAR2(64)", ""),
            ("triggered_rules_text", "VARCHAR2(500)", ""),
            ("explanation_summary", "VARCHAR2(1000)", ""),
        ],
        header_color="#991B1B"
    )

    # Connector lines (1-to-many)
    conn_style = dict(color="#475569", linewidth=1.8, zorder=1)
    ax.plot([0.38, 0.48], [0.72, 0.72], **conn_style)
    ax.text(0.43, 0.74, "1 : N", fontsize=8.5, fontweight="bold", color="#334155", ha="center")

    ax.plot([0.38, 0.48], [0.28, 0.28], **conn_style)
    ax.text(0.43, 0.30, "1 : N", fontsize=8.5, fontweight="bold", color="#334155", ha="center")

    ax.plot([0.90, 1.00], [0.62, 0.62], **conn_style)
    ax.text(0.95, 0.64, "1 : N", fontsize=8.5, fontweight="bold", color="#334155", ha="center")

    plt.tight_layout()
    plt.savefig(out_path, dpi=180, bbox_inches="tight", facecolor="#F8FAFC")
    plt.close(fig)
    print(f"Generated ER diagram at {out_path}")


if __name__ == "__main__":
    main()
