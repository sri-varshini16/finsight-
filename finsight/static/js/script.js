/**
 * Finsight – Frontend Interactions & Chart.js Visualizations
 */

document.addEventListener("DOMContentLoaded", () => {
    initSidebarToggle();
    initAutoDismissAlerts();
    initDeleteModal();
    initTransactionTypeCategories();
    initDashboardCharts();
    initBudgetChart();
    initReportCharts();
    initAssetAllocationChart();
    initPortfolioPerformanceChart();
    initAnalyticsChart();
    initInvestmentTxForm();
    initGoalContributionModal();
    initQuickPriceModal();
});

/**
 * Mobile & tablet responsive sidebar drawer toggle.
 */
function initSidebarToggle() {
    const sidebar = document.getElementById("sidebar");
    const overlay = document.getElementById("sidebarOverlay");
    const toggleBtn = document.getElementById("sidebarToggleBtn");
    const closeBtn = document.getElementById("sidebarCloseBtn");

    if (!sidebar) return;

    const openSidebar = () => {
        sidebar.classList.add("show");
        if (overlay) overlay.classList.add("show");
    };

    const closeSidebar = () => {
        sidebar.classList.remove("show");
        if (overlay) overlay.classList.remove("show");
    };

    if (toggleBtn) toggleBtn.addEventListener("click", openSidebar);
    if (closeBtn) closeBtn.addEventListener("click", closeSidebar);
    if (overlay) overlay.addEventListener("click", closeSidebar);
}

/**
 * Automatically fade out non-error flash alerts after 5 seconds.
 */
function initAutoDismissAlerts() {
    const alerts = document.querySelectorAll(".alert[data-auto-dismiss='true']");
    alerts.forEach((alertEl) => {
        setTimeout(() => {
            if (window.bootstrap && window.bootstrap.Alert) {
                const bsAlert = window.bootstrap.Alert.getOrCreateInstance(alertEl);
                bsAlert.close();
            }
        }, 5000);
    });
}

/**
 * Populate and trigger the Bootstrap confirmation modal before deleting items.
 */
function initDeleteModal() {
    const modalEl = document.getElementById("confirmDeleteModal");
    if (!modalEl) return;

    const formEl = document.getElementById("confirmDeleteForm");
    const messageEl = document.getElementById("confirmDeleteMessage");

    modalEl.addEventListener("show.bs.modal", (event) => {
        const trigger = event.relatedTarget;
        if (!trigger) return;

        const actionUrl = trigger.getAttribute("data-action");
        const itemLabel = trigger.getAttribute("data-label") || "this item";

        if (formEl && actionUrl) {
            formEl.setAttribute("action", actionUrl);
        }
        if (messageEl) {
            messageEl.textContent = `Are you sure you want to delete ${itemLabel}? This action cannot be undone.`;
        }
    });
}

/**
 * Dynamically switch category dropdown options between Income and Expense
 * on Add / Edit Transaction forms.
 */
function initTransactionTypeCategories() {
    const typeRadios = document.querySelectorAll("input[name='type']");
    const categorySelect = document.getElementById("categorySelect");
    const dataNode = document.getElementById("categoryOptionsData");

    if (!typeRadios.length || !categorySelect || !dataNode) return;

    const categories = JSON.parse(dataNode.textContent);
    const initialCategory = categorySelect.getAttribute("data-selected") || "";

    const populateCategories = (txType, selectedValue) => {
        const list = txType === "Income" ? categories.income : categories.expense;
        categorySelect.innerHTML = "";

        const placeholder = document.createElement("option");
        placeholder.value = "";
        placeholder.textContent = `Select ${txType.toLowerCase()} category...`;
        categorySelect.appendChild(placeholder);

        list.forEach((cat) => {
            const option = document.createElement("option");
            option.value = cat;
            option.textContent = cat;
            if (cat === selectedValue) {
                option.selected = true;
            }
            categorySelect.appendChild(option);
        });
    };

    const checkedRadio = document.querySelector("input[name='type']:checked");
    if (checkedRadio) {
        populateCategories(checkedRadio.value, initialCategory);
    }

    typeRadios.forEach((radio) => {
        radio.addEventListener("change", () => {
            populateCategories(radio.value, "");
        });
    });
}

/**
 * Shared Chart.js theme defaults for dark navy & purple UI.
 */
function getChartDefaults() {
    const currencySymbol = document.body.getAttribute("data-currency") || "$";

    if (window.Chart) {
        Chart.defaults.color = "#94a3b8";
        Chart.defaults.font.family = "'Plus Jakarta Sans', 'Inter', sans-serif";
        Chart.defaults.plugins.tooltip.backgroundColor = "rgba(12, 18, 37, 0.96)";
        Chart.defaults.plugins.tooltip.titleColor = "#f1f5f9";
        Chart.defaults.plugins.tooltip.bodyColor = "#cbd5e1";
        Chart.defaults.plugins.tooltip.borderColor = "rgba(139, 92, 246, 0.45)";
        Chart.defaults.plugins.tooltip.borderWidth = 1;
        Chart.defaults.plugins.tooltip.padding = 12;
        Chart.defaults.plugins.tooltip.cornerRadius = 10;
    }

    const formatMoney = (val) => {
        const num = Number(val || 0);
        const sign = num < 0 ? "-" : "";
        return `${sign}${currencySymbol}${Math.abs(num).toLocaleString(undefined, {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2,
        })}`;
    };

    return { currencySymbol, formatMoney };
}

const DOUGHNUT_PALETTE = [
    "#22d3ee",
    "#8b5cf6",
    "#34d399",
    "#f43f5e",
    "#fbbf24",
    "#38bdf8",
    "#c084fc",
    "#fb7185",
    "#2dd4bf",
    "#a78bfa",
    "#f97316",
    "#60a5fa",
];

/**
 * Initialize the 3 interactive charts on the Dashboard.
 */
function initDashboardCharts() {
    const dataEl = document.getElementById("dashboardChartData");
    if (!dataEl || !window.Chart) return;

    const payload = JSON.parse(dataEl.textContent);
    const { formatMoney, currencySymbol } = getChartDefaults();

    // 1. Income vs Expense Bar Chart
    const barCanvas = document.getElementById("incomeExpenseBarChart");
    if (barCanvas) {
        new Chart(barCanvas, {
            type: "bar",
            data: {
                labels: payload.months,
                datasets: [
                    {
                        label: "Income",
                        data: payload.income,
                        backgroundColor: "rgba(34, 211, 238, 0.78)",
                        borderColor: "#22d3ee",
                        borderWidth: 1,
                        borderRadius: 8,
                        barPercentage: 0.72,
                    },
                    {
                        label: "Expenses",
                        data: payload.expenses,
                        backgroundColor: "rgba(139, 92, 246, 0.78)",
                        borderColor: "#8b5cf6",
                        borderWidth: 1,
                        borderRadius: 8,
                        barPercentage: 0.72,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                interaction: { mode: "index", intersect: false },
                scales: {
                    x: {
                        grid: { display: false },
                    },
                    y: {
                        beginAtZero: true,
                        grid: { color: "rgba(148, 163, 184, 0.1)" },
                        ticks: {
                            callback: (value) => `${currencySymbol}${value.toLocaleString()}`,
                        },
                    },
                },
                plugins: {
                    legend: { position: "top", align: "end" },
                    tooltip: {
                        callbacks: {
                            label: (ctx) => `${ctx.dataset.label}: ${formatMoney(ctx.raw)}`,
                        },
                    },
                },
            },
        });
    }

    // 2. Monthly Financial Trend Line Chart
    const trendCanvas = document.getElementById("financialTrendLineChart");
    if (trendCanvas) {
        new Chart(trendCanvas, {
            type: "line",
            data: {
                labels: payload.months,
                datasets: [
                    {
                        label: "Income",
                        data: payload.income,
                        borderColor: "#22d3ee",
                        backgroundColor: "rgba(34, 211, 238, 0.12)",
                        tension: 0.35,
                        fill: true,
                        pointRadius: 4,
                        pointHoverRadius: 6,
                    },
                    {
                        label: "Expenses",
                        data: payload.expenses,
                        borderColor: "#f43f5e",
                        backgroundColor: "rgba(244, 63, 94, 0.08)",
                        tension: 0.35,
                        fill: true,
                        pointRadius: 4,
                        pointHoverRadius: 6,
                    },
                    {
                        label: "Net Savings",
                        data: payload.savings,
                        borderColor: "#a855f7",
                        borderDash: [5, 4],
                        tension: 0.35,
                        fill: false,
                        pointRadius: 4,
                        pointHoverRadius: 6,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                interaction: { mode: "index", intersect: false },
                scales: {
                    x: { grid: { display: false } },
                    y: {
                        grid: { color: "rgba(148, 163, 184, 0.1)" },
                        ticks: {
                            callback: (value) => `${currencySymbol}${value.toLocaleString()}`,
                        },
                    },
                },
                plugins: {
                    legend: { position: "top", align: "end" },
                    tooltip: {
                        callbacks: {
                            label: (ctx) => `${ctx.dataset.label}: ${formatMoney(ctx.raw)}`,
                        },
                    },
                },
            },
        });
    }

    // 3. Expense Category Doughnut Chart (with Month / All-Time switcher)
    const doughnutCanvas = document.getElementById("expenseDoughnutChart");
    const emptyMsg = document.getElementById("doughnutEmptyState");
    const scopeButtons = document.querySelectorAll("[data-category-scope]");

    if (doughnutCanvas) {
        let doughnutChart = null;

        const renderDoughnut = (scope) => {
            const dataset =
                scope === "month" ? payload.categoriesMonth : payload.categoriesAll;
            const hasData = dataset && dataset.labels && dataset.labels.length > 0;

            if (!hasData) {
                doughnutCanvas.classList.add("d-none");
                if (emptyMsg) emptyMsg.classList.remove("d-none");
                return;
            }

            doughnutCanvas.classList.remove("d-none");
            if (emptyMsg) emptyMsg.classList.add("d-none");

            if (doughnutChart) {
                doughnutChart.destroy();
            }

            doughnutChart = new Chart(doughnutCanvas, {
                type: "doughnut",
                data: {
                    labels: dataset.labels,
                    datasets: [
                        {
                            data: dataset.values,
                            backgroundColor: DOUGHNUT_PALETTE.slice(0, dataset.labels.length),
                            borderColor: "#121a33",
                            borderWidth: 3,
                            hoverOffset: 8,
                        },
                    ],
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    cutout: "66%",
                    plugins: {
                        legend: {
                            position: "bottom",
                            labels: { boxWidth: 12, padding: 14 },
                        },
                        tooltip: {
                            callbacks: {
                                label: (ctx) => {
                                    const total = ctx.dataset.data.reduce((a, b) => a + b, 0);
                                    const pct = total > 0 ? ((ctx.raw / total) * 100).toFixed(1) : 0;
                                    return `${ctx.label}: ${formatMoney(ctx.raw)} (${pct}%)`;
                                },
                            },
                        },
                    },
                },
            });
        };

        // Default to 'all' if 'month' is empty, otherwise 'month'
        const initialScope =
            payload.categoriesMonth.labels.length > 0 ? "month" : "all";
        scopeButtons.forEach((btn) => {
            if (btn.getAttribute("data-category-scope") === initialScope) {
                btn.classList.add("active");
            } else {
                btn.classList.remove("active");
            }

            btn.addEventListener("click", () => {
                scopeButtons.forEach((b) => b.classList.remove("active"));
                btn.classList.add("active");
                renderDoughnut(btn.getAttribute("data-category-scope"));
            });
        });

        renderDoughnut(initialScope);
    }
}

/**
 * Initialize Planned vs Actual comparison chart on the Budgets page.
 */
function initBudgetChart() {
    const dataEl = document.getElementById("budgetChartData");
    const canvas = document.getElementById("budgetComparisonChart");
    if (!dataEl || !canvas || !window.Chart) return;

    const payload = JSON.parse(dataEl.textContent);
    if (!payload.labels || payload.labels.length === 0) return;

    const { formatMoney, currencySymbol } = getChartDefaults();

    new Chart(canvas, {
        type: "bar",
        data: {
            labels: payload.labels,
            datasets: [
                {
                    label: "Planned Budget",
                    data: payload.planned,
                    backgroundColor: "rgba(34, 211, 238, 0.72)",
                    borderColor: "#22d3ee",
                    borderWidth: 1,
                    borderRadius: 7,
                },
                {
                    label: "Actual Expenses",
                    data: payload.actual,
                    backgroundColor: "rgba(139, 92, 246, 0.78)",
                    borderColor: "#8b5cf6",
                    borderWidth: 1,
                    borderRadius: 7,
                },
            ],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: { mode: "index", intersect: false },
            scales: {
                x: { grid: { display: false } },
                y: {
                    beginAtZero: true,
                    grid: { color: "rgba(148, 163, 184, 0.1)" },
                    ticks: {
                        callback: (value) => `${currencySymbol}${value.toLocaleString()}`,
                    },
                },
            },
            plugins: {
                legend: { position: "top", align: "end" },
                tooltip: {
                    callbacks: {
                        label: (ctx) => `${ctx.dataset.label}: ${formatMoney(ctx.raw)}`,
                    },
                },
            },
        },
    });
}

/**
 * Initialize charts on the Financial Reports page.
 */
function initReportCharts() {
    const dataEl = document.getElementById("reportChartData");
    if (!dataEl || !window.Chart) return;

    const payload = JSON.parse(dataEl.textContent);
    const { formatMoney, currencySymbol } = getChartDefaults();

    const compCanvas = document.getElementById("reportComparisonChart");
    if (compCanvas && payload.comparison) {
        new Chart(compCanvas, {
            type: "bar",
            data: {
                labels: payload.comparison.labels,
                datasets: [
                    {
                        label: "Income",
                        data: payload.comparison.income,
                        backgroundColor: "rgba(16, 185, 129, 0.75)",
                        borderColor: "#10b981",
                        borderWidth: 1,
                        borderRadius: 8,
                    },
                    {
                        label: "Expenses",
                        data: payload.comparison.expenses,
                        backgroundColor: "rgba(244, 63, 94, 0.75)",
                        borderColor: "#f43f5e",
                        borderWidth: 1,
                        borderRadius: 8,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    x: { grid: { display: false } },
                    y: {
                        beginAtZero: true,
                        grid: { color: "rgba(148, 163, 184, 0.1)" },
                        ticks: {
                            callback: (value) => `${currencySymbol}${value.toLocaleString()}`,
                        },
                    },
                },
                plugins: {
                    legend: { position: "top", align: "end" },
                    tooltip: {
                        callbacks: {
                            label: (ctx) => `${ctx.dataset.label}: ${formatMoney(ctx.raw)}`,
                        },
                    },
                },
            },
        });
    }

    const catCanvas = document.getElementById("reportCategoryChart");
    if (catCanvas && payload.expenseCategories && payload.expenseCategories.labels.length > 0) {
        new Chart(catCanvas, {
            type: "doughnut",
            data: {
                labels: payload.expenseCategories.labels,
                datasets: [
                    {
                        data: payload.expenseCategories.values,
                        backgroundColor: DOUGHNUT_PALETTE.slice(
                            0,
                            payload.expenseCategories.labels.length
                        ),
                        borderColor: "#121a33",
                        borderWidth: 3,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: "62%",
                plugins: {
                    legend: { position: "bottom", labels: { boxWidth: 12, padding: 12 } },
                    tooltip: {
                        callbacks: {
                            label: (ctx) => `${ctx.label}: ${formatMoney(ctx.raw)}`,
                        },
                    },
                },
            },
        });
    }
}


/**
 * Render Asset Allocation Doughnut Chart with Total Portfolio Value in center.
 */
function initAssetAllocationChart() {
    const dataEl = document.getElementById("allocationChartData");
    const canvas = document.getElementById("assetAllocationDoughnut");
    if (!dataEl || !canvas || !window.Chart) return;

    const payload = JSON.parse(dataEl.textContent);
    if (!payload.labels || payload.labels.length === 0) return;

    const { formatMoney } = getChartDefaults();
    const totalLabel = formatMoney(payload.totalValue || 0);

    const centerTextPlugin = {
        id: "centerPortfolioText",
        beforeDraw(chart) {
            const { width, height, ctx } = chart;
            const meta = chart.getDatasetMeta(0);
            if (!meta || !meta.data || !meta.data.length) return;

            const centerX = meta.data[0].x;
            const centerY = meta.data[0].y;

            ctx.save();
            ctx.textAlign = "center";
            ctx.textBaseline = "middle";

            ctx.font = "600 11px 'Plus Jakarta Sans', sans-serif";
            ctx.fillStyle = "#94a3b8";
            ctx.fillText("TOTAL VALUE", centerX, centerY - 12);

            ctx.font = "700 16px 'Plus Jakarta Sans', sans-serif";
            ctx.fillStyle = "#f1f5f9";
            ctx.fillText(totalLabel, centerX, centerY + 10);
            ctx.restore();
        },
    };

    new Chart(canvas, {
        type: "doughnut",
        data: {
            labels: payload.labels,
            datasets: [
                {
                    data: payload.values,
                    backgroundColor: DOUGHNUT_PALETTE.slice(0, payload.labels.length),
                    borderColor: "#121a33",
                    borderWidth: 3,
                    hoverOffset: 8,
                },
            ],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            cutout: "70%",
            plugins: {
                legend: {
                    position: "bottom",
                    labels: { boxWidth: 12, padding: 14 },
                },
                tooltip: {
                    callbacks: {
                        label: (ctx) => {
                            const total = ctx.dataset.data.reduce((a, b) => a + b, 0);
                            const pct = total > 0 ? ((ctx.raw / total) * 100).toFixed(1) : 0;
                            return `${ctx.label}: ${formatMoney(ctx.raw)} (${pct}%)`;
                        },
                    },
                },
            },
        },
        plugins: [centerTextPlugin],
    });
}

/**
 * Render Portfolio Performance Line Chart with optional NIFTY 50 Sample Benchmark.
 */
function initPortfolioPerformanceChart() {
    const dataEl = document.getElementById("performanceChartData");
    const canvas = document.getElementById("portfolioPerformanceChart");
    if (!dataEl || !canvas || !window.Chart) return;

    const payload = JSON.parse(dataEl.textContent);
    const toggleEl = document.getElementById("toggleNiftyBenchmark");
    const { formatMoney, currencySymbol } = getChartDefaults();

    const buildDatasets = (showBenchmark) => {
        const datasets = [
            {
                label: "Portfolio Value",
                data: payload.values,
                borderColor: "#22d3ee",
                backgroundColor: "rgba(34, 211, 238, 0.14)",
                tension: 0.35,
                fill: true,
                pointRadius: 4,
                pointHoverRadius: 6,
            },
            {
                label: "Invested Amount",
                data: payload.invested,
                borderColor: "#8b5cf6",
                backgroundColor: "rgba(139, 92, 246, 0.08)",
                borderDash: [5, 4],
                tension: 0.3,
                fill: false,
                pointRadius: 3,
            },
        ];

        if (showBenchmark && payload.niftySample) {
            datasets.push({
                label: "NIFTY 50 (Sample Benchmark)",
                data: payload.niftySample,
                borderColor: "#fbbf24",
                borderDash: [3, 3],
                tension: 0.35,
                fill: false,
                pointRadius: 3,
            });
        }
        return datasets;
    };

    const perfChart = new Chart(canvas, {
        type: "line",
        data: {
            labels: payload.labels,
            datasets: buildDatasets(toggleEl ? toggleEl.checked : false),
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: { mode: "index", intersect: false },
            scales: {
                x: { grid: { display: false } },
                y: {
                    beginAtZero: true,
                    grid: { color: "rgba(148, 163, 184, 0.1)" },
                    ticks: {
                        callback: (value) => `${currencySymbol}${value.toLocaleString()}`,
                    },
                },
            },
            plugins: {
                legend: { position: "top", align: "end" },
                tooltip: {
                    callbacks: {
                        label: (ctx) => `${ctx.dataset.label}: ${formatMoney(ctx.raw)}`,
                    },
                },
            },
        },
    });

    if (toggleEl) {
        toggleEl.addEventListener("change", () => {
            perfChart.data.datasets = buildDatasets(toggleEl.checked);
            perfChart.update();
        });
    }
}

/**
 * Combined Cash Savings vs Investment Portfolio chart on Analytics page.
 */
function initAnalyticsChart() {
    const dataEl = document.getElementById("analyticsChartData");
    const canvas = document.getElementById("combinedAnalyticsChart");
    if (!dataEl || !canvas || !window.Chart) return;

    const payload = JSON.parse(dataEl.textContent);
    const { formatMoney, currencySymbol } = getChartDefaults();

    new Chart(canvas, {
        type: "bar",
        data: {
            labels: payload.labels,
            datasets: [
                {
                    label: "Monthly Cash Savings",
                    data: payload.cashSavings,
                    backgroundColor: "rgba(16, 185, 129, 0.72)",
                    borderColor: "#10b981",
                    borderWidth: 1,
                    borderRadius: 7,
                },
                {
                    label: "Portfolio Value",
                    data: payload.portfolioValue,
                    backgroundColor: "rgba(34, 211, 238, 0.72)",
                    borderColor: "#22d3ee",
                    borderWidth: 1,
                    borderRadius: 7,
                },
            ],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: { mode: "index", intersect: false },
            scales: {
                x: { grid: { display: false } },
                y: {
                    grid: { color: "rgba(148, 163, 184, 0.1)" },
                    ticks: {
                        callback: (value) => `${currencySymbol}${value.toLocaleString()}`,
                    },
                },
            },
            plugins: {
                legend: { position: "top", align: "end" },
                tooltip: {
                    callbacks: {
                        label: (ctx) => `${ctx.dataset.label}: ${formatMoney(ctx.raw)}`,
                    },
                },
            },
        },
    });
}

/**
 * Live Total Amount calculation & holding selector sync on Buy/Sell form.
 */
function initInvestmentTxForm() {
    const holdingSelect = document.getElementById("holdingSelect");
    const nameInput = document.getElementById("investmentNameInput");
    const assetSelect = document.getElementById("assetTypeSelect");
    const qtyInput = document.getElementById("invQuantity");
    const priceInput = document.getElementById("invPrice");
    const totalPreview = document.getElementById("invTotalPreview");
    const ownedHint = document.getElementById("ownedQuantityHint");

    if (!qtyInput || !priceInput) return;

    const { formatMoney } = getChartDefaults();

    const updateTotal = () => {
        const qty = parseFloat(qtyInput.value || 0);
        const price = parseFloat(priceInput.value || 0);
        if (totalPreview) {
            totalPreview.textContent = formatMoney(qty * price);
        }
    };

    qtyInput.addEventListener("input", updateTotal);
    priceInput.addEventListener("input", updateTotal);
    updateTotal();

    if (holdingSelect) {
        const syncHolding = () => {
            const selected = holdingSelect.options[holdingSelect.selectedIndex];
            if (!selected || !selected.value) {
                if (ownedHint) ownedHint.textContent = "";
                return;
            }
            const name = selected.getAttribute("data-name") || "";
            const asset = selected.getAttribute("data-asset") || "Equity";
            const price = selected.getAttribute("data-price") || "";
            const qty = selected.getAttribute("data-qty") || "0";

            if (nameInput) nameInput.value = name;
            if (assetSelect) assetSelect.value = asset;
            if (priceInput && !priceInput.value) priceInput.value = price;
            if (ownedHint) ownedHint.textContent = `Currently owned: ${qty} unit(s)`;
            updateTotal();
        };

        holdingSelect.addEventListener("change", syncHolding);
        syncHolding();
    }
}

/**
 * Wire up the "Add Money" contribution modal on the Financial Goals page.
 */
function initGoalContributionModal() {
    const modalEl = document.getElementById("goalContributeModal");
    if (!modalEl) return;

    const formEl = document.getElementById("goalContributeForm");
    const titleEl = document.getElementById("goalContributeTitle");

    modalEl.addEventListener("show.bs.modal", (event) => {
        const trigger = event.relatedTarget;
        if (!trigger) return;
        const actionUrl = trigger.getAttribute("data-action");
        const goalName = trigger.getAttribute("data-goal-name") || "Goal";
        if (formEl && actionUrl) formEl.setAttribute("action", actionUrl);
        if (titleEl) titleEl.textContent = `Add Savings to "${goalName}"`;
    });
}

/**
 * Wire up the Quick Market Price Update modal on the Holdings page.
 */
function initQuickPriceModal() {
    const modalEl = document.getElementById("quickPriceModal");
    if (!modalEl) return;

    const formEl = document.getElementById("quickPriceForm");
    const nameEl = document.getElementById("quickPriceHoldingName");
    const inputEl = document.getElementById("quickPriceInput");

    modalEl.addEventListener("show.bs.modal", (event) => {
        const trigger = event.relatedTarget;
        if (!trigger) return;
        const actionUrl = trigger.getAttribute("data-action");
        const holdingName = trigger.getAttribute("data-name") || "Holding";
        const currentPrice = trigger.getAttribute("data-price") || "";

        if (formEl && actionUrl) formEl.setAttribute("action", actionUrl);
        if (nameEl) nameEl.textContent = holdingName;
        if (inputEl) inputEl.value = currentPrice;
    });
}
