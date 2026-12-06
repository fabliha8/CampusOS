
document.addEventListener("DOMContentLoaded", () => {

    // ==========================================
    // 1. GLOBAL VARIABLES
    // ==========================================

    const $ = id => document.getElementById(id);

    const algorithms = ["fcfs", "sstf", "scan", "c_scan", "look"];

    const algorithmNames = {
        fcfs: "FCFS",
        sstf: "SSTF",
        scan: "SCAN",
        c_scan: "C-SCAN",
        look: "LOOK"
    };

    let lastSimulation = null;
    let learningSteps = [];
    let currentStep = 0;
    let learningTimer = null;

    // ==========================================
    // 2. MODE NAVIGATION
    // ==========================================

    const modeTabs = document.querySelectorAll(".mode-tab");
    const modePanels = document.querySelectorAll(".mode-panel");

    modeTabs.forEach(tab => {
        tab.addEventListener("click", () => {
            stopLearning();

            const selectedMode = tab.dataset.mode;

            modeTabs.forEach(item => {
                item.classList.toggle("active", item === tab);
            });

            modePanels.forEach(panel => {
                panel.classList.toggle(
                    "active",
                    panel.id === selectedMode + "Mode"
                );
            });
        });
    });

    // ==========================================
    // 3. COMMON HELPERS
    // ==========================================

    function algorithmName(algorithm) {
        return algorithmNames[algorithm] || algorithm.toUpperCase();
    }

    function normalizeAlgorithm(value) {
        return value.toLowerCase().replace("-", "_");
    }

    function readConfiguration() {
        const rawRequests = $("requests")?.value.trim() || "";

        const requests = rawRequests
            .split(",")
            .map(value => value.trim())
            .filter(value => value !== "")
            .map(Number);

        const head = Number($("head")?.value);
        const diskSize = Number($("diskSize")?.value);
        const direction = $("direction")?.value.toLowerCase() || "right";
        const algorithm = normalizeAlgorithm(
            $("algorithm")?.value || "fcfs"
        );

        if (
            !rawRequests ||
            requests.length === 0 ||
            requests.some(value => !Number.isInteger(value))
        ) {
            throw new Error(
                "Enter valid disk requests. Example: 82,170,43,140,24"
            );
        }

        if (!Number.isInteger(diskSize) || diskSize < 2) {
            throw new Error("Disk size must be at least 2.");
        }

        if (
            !Number.isInteger(head) ||
            head < 0 ||
            head >= diskSize
        ) {
            throw new Error(
                `Head position must be between 0 and ${diskSize - 1}.`
            );
        }

        if (requests.some(value => value < 0 || value >= diskSize)) {
            throw new Error(
                `All requests must be between 0 and ${diskSize - 1}.`
            );
        }

        if (!["left", "right"].includes(direction)) {
            throw new Error("Select a valid head direction.");
        }

        return {
            algorithm,
            requests,
            head,
            diskSize,
            direction
        };
    }

    // ==========================================
    // 4. API RESPONSE HANDLING
    // ==========================================

    function extractResult(data) {
        const result = data.result || data.data || data;

        const rawSequence =
            result.sequence ||
            result.seek_sequence ||
            result.movement_sequence ||
            result.order ||
            result.seek_order;

        if (
            !Array.isArray(rawSequence) ||
            rawSequence.length === 0
        ) {
            console.error("Unexpected scheduling API response:", data);

            throw new Error(
                "Movement sequence was not found in the API response. Check the browser console."
            );
        }

        const sequence = rawSequence.map(Number);

        if (sequence.some(value => !Number.isInteger(value))) {
            throw new Error("The API returned an invalid movement sequence.");
        }

        let totalMovement = Number(
            result.total_movement ??
            result.total_head_movement ??
            result.total_seek_movement
        );

        if (!Number.isFinite(totalMovement)) {
            totalMovement = sequence
                .slice(1)
                .reduce(
                    (total, position, index) =>
                        total + Math.abs(position - sequence[index]),
                    0
                );
        }

        let averageMovement = Number(
            result.average_movement ??
            result.average_seek_length ??
            result.average_movement_per_request
        );

        if (!Number.isFinite(averageMovement)) {
            averageMovement = sequence.length > 1
                ? totalMovement / (sequence.length - 1)
                : 0;
        }

        return {
            sequence,
            totalMovement,
            averageMovement
        };
    }

    async function runAlgorithm(config, algorithm) {
        const response = await fetch("/api/scheduling/run", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                algorithm: normalizeAlgorithm(algorithm),
                requests: config.requests,
                head: config.head,
                disk_size: config.diskSize,
                direction: config.direction
            })
        });

        let data;

        try {
            data = await response.json();
        } catch (error) {
            throw new Error("Server did not return valid JSON.");
        }

        if (!response.ok || data.success === false) {
            throw new Error(
                data.error ||
                data.message ||
                `Scheduling API error: ${response.status}`
            );
        }

        return extractResult(data);
    }

    // ==========================================
    // 5. SIMULATION RESULT
    // ==========================================

    function displaySimulation(config, result) {
        const resultBox = $("schedulingResult");

        if (!resultBox) {
            throw new Error(
                "HTML element #schedulingResult was not found."
            );
        }

        resultBox.hidden = false;

        resultBox.style.display = "";

        $("resultSummary").innerHTML = `
            <div class="result-stat">
                <span>Algorithm</span>
                <strong>${algorithmName(config.algorithm)}</strong>
            </div>

            <div class="result-stat">
                <span>Total Head Movement</span>
                <strong>${result.totalMovement}</strong>
            </div>

            <div class="result-stat">
                <span>Average Movement</span>
                <strong>${result.averageMovement.toFixed(2)}</strong>
            </div>

            <div class="result-stat">
                <span>Requests</span>
                <strong>${config.requests.length}</strong>
            </div>
        `;

        $("movementSequence").innerHTML = result.sequence
            .map((position, index) => `
                <span class="movement-node">${position}</span>

                ${
                    index < result.sequence.length - 1
                        ? '<span class="movement-arrow">→</span>'
                        : ""
                }
            `)
            .join("");

        $("movementDetails").innerHTML = result.sequence
            .slice(1)
            .map((position, index) => {
                const previous = result.sequence[index];
                const distance = Math.abs(position - previous);

                return `
                    <div class="movement-detail">
                        <span>Step ${index + 1}</span>
                        <strong>${previous} → ${position}</strong>
                        <span>${distance} cylinders</span>
                    </div>
                `;
            })
            .join("");

        resultBox.scrollIntoView({
            behavior: "smooth",
            block: "nearest"
        });
    }

    // ==========================================
    // 6. SIMULATION FORM
    // ==========================================

    const schedulingForm = $("schedulingForm");

    if (schedulingForm) {
        schedulingForm.addEventListener("submit", async event => {
            event.preventDefault();

            const button = $("runSchedulingBtn");

            try {
                const config = readConfiguration();

                if (!algorithms.includes(config.algorithm)) {
                    throw new Error("Select a valid scheduling algorithm.");
                }

                stopLearning();

                if (button) {
                    button.disabled = true;
                    button.textContent = "Running Simulation...";
                }

                const result = await runAlgorithm(
                    config,
                    config.algorithm
                );

                lastSimulation = {
                    config,
                    result
                };

                displaySimulation(config, result);

                prepareLearning();

            } catch (error) {
                console.error("Scheduling simulation error:", error);
                alert(error.message);
            } finally {
                if (button) {
                    button.disabled = false;
                    button.textContent = "▶ Run Simulation";
                }
            }
        });
    }

    // ==========================================
    // 7. NODE ANIMATION SETUP
    // ==========================================

    function prepareLearning() {
        if (!lastSimulation) return;

        stopLearning();

        const { config, result } = lastSimulation;

        const learningArea = $("learningArea");

        if (learningArea) {
            learningArea.hidden = false;
        }

        learningSteps = result.sequence.map((position, index) => ({
            position,
            previous: index === 0
                ? null
                : result.sequence[index - 1],
            distance: index === 0
                ? 0
                : Math.abs(position - result.sequence[index - 1]),
            index
        }));

        currentStep = 0;

        $("learningAlgorithm").textContent =
            algorithmName(config.algorithm);

        $("playLearning").disabled = learningSteps.length <= 1;

        renderLearningStep(0);

    }

    // ==========================================
    // 8. STEP EXPLANATION
    // ==========================================

    function getStepExplanation(step, config) {
        const algorithm = config.algorithm;

        if (step.index === 0) {
            return `
                <h3>Starting Position</h3>
                <p>
                    The disk head starts at cylinder
                    <strong>${step.position}</strong>.
                    The scheduler will now process the disk requests.
                </p>
            `;
        }

        const isWrapAround =
            algorithm === "c_scan" &&
            Math.abs(step.position - step.previous) > config.diskSize / 2;

        const isBoundary =
            (algorithm === "scan" || algorithm === "c_scan") &&
            (
                step.position === 0 ||
                step.position === config.diskSize - 1
            );

        if (isWrapAround) {
            return `
                <h3>C-SCAN: Circular Movement</h3>

                <p>
                    The head moves from cylinder
                    <strong>${step.previous}</strong> to
                    <strong>${step.position}</strong>.
                </p>

                <p>
                    The head reaches one end of the disk and wraps around
                    to the opposite end to continue servicing requests.
                </p>

                <p class="step-distance">
                    Wrap-around movement
                </p>
            `;
        }

        if (isBoundary) {
            return `
                <h3>${algorithmName(algorithm)}: Disk Boundary</h3>

                <p>
                    The head reaches cylinder
                    <strong>${step.position}</strong>, which is a disk boundary.
                </p>

                <p>
                    ${
                        algorithm === "scan"
                            ? "SCAN reaches the disk boundary before reversing direction."
                            : "C-SCAN reaches the disk boundary before wrapping around."
                    }
                </p>

                <p class="step-distance">
                    Movement: <strong>${step.distance} cylinders</strong>
                </p>
            `;
        }

        const explanations = {
            fcfs: `
                <h3>FCFS: First Come, First Served</h3>
                <p>
                    The head moves from ${step.previous} to ${step.position}.
                    FCFS processes requests in their original arrival order.
                </p>
            `,

            sstf: `
                <h3>SSTF: Shortest Seek Time First</h3>
                <p>
                    The head moves from ${step.previous} to ${step.position}.
                    SSTF selects the nearest pending request from the
                    current head position.
                </p>
            `,

            scan: `
                <h3>SCAN: Elevator Algorithm</h3>
                <p>
                    The head moves from ${step.previous} to ${step.position}.
                    It services requests while moving in one direction
                    and reverses at the disk boundary.
                </p>
            `,

            c_scan: `
                <h3>C-SCAN: Circular SCAN</h3>
                <p>
                    The head moves from ${step.previous} to ${step.position}.
                    It services requests in one direction before wrapping
                    around to the opposite end.
                </p>
            `,

            look: `
                <h3>LOOK Scheduling</h3>
                <p>
                    The head moves from ${step.previous} to ${step.position}.
                    LOOK reverses at the last pending request in that
                    direction instead of travelling to the disk boundary.
                </p>
            `
        };

        return `
            ${explanations[algorithm] || ""}

            <p class="step-distance">
                Movement in this step:
                <strong>${step.distance} cylinders</strong>
            </p>
        `;
    }

    // ==========================================
    // 9. HORIZONTAL NODE-TO-NODE TIMELINE
    // ==========================================

    function renderNodeTimeline(step, config) {
        const container = $("learningTrack");

        if (!container) return;

        const sequence = lastSimulation.result.sequence;

        let timelineHTML = "";

        sequence.forEach((position, index) => {

            const visited = index < step.index;
            const active = index === step.index;

            let nodeClass = "timeline-node";

            if (visited) nodeClass += " visited";
            if (active) nodeClass += " active";

            let nodeType = "REQUEST";

            if (index === 0) {
                nodeType = "START";
            } else if (
                config.algorithm === "c_scan" &&
                Math.abs(position - sequence[index - 1]) >
                config.diskSize / 2
            ) {
                nodeType = "WRAP";
            } else if (
                (config.algorithm === "scan" ||
                 config.algorithm === "c_scan") &&
                (position === 0 || position === config.diskSize - 1)
            ) {
                nodeType = "BOUNDARY";
            }

            timelineHTML += `
                <div class="${nodeClass}" data-step="${index}">

                    <span class="timeline-node-type">
                        ${nodeType}
                    </span>

                    <div class="timeline-node-circle">
                        ${position}
                    </div>

                    <span class="timeline-node-number">
                        Node ${index + 1}
                    </span>

                </div>
            `;

            if (index < sequence.length - 1) {
                const completed = index < step.index;

                const isWrap =
                    config.algorithm === "c_scan" &&
                    Math.abs(sequence[index + 1] - position) >
                    config.diskSize / 2;

                timelineHTML += `
                    <div class="
                        timeline-connector
                        ${completed ? "completed" : ""}
                        ${isWrap ? "wrap-connector" : ""}
                    ">
                        <span class="timeline-connector-arrow">
                            ${isWrap ? "↻" : "➜"}
                        </span>
                    </div>
                `;
            }

        });

        container.innerHTML = `
            <div class="node-timeline">
                ${timelineHTML}
            </div>
        `;

        const activeNode = container.querySelector(
            ".timeline-node.active"
        );

        if (activeNode) {
            activeNode.scrollIntoView({
                behavior: "smooth",
                block: "nearest",
                inline: "center"
            });
        }
    }

    // ==========================================
    // 10. RENDER CURRENT STEP
    // ==========================================

    function renderLearningStep(index) {
        if (!learningSteps.length || !lastSimulation) return;

        currentStep = Math.max(
            0,
            Math.min(index, learningSteps.length - 1)
        );

        const step = learningSteps[currentStep];
        const config = lastSimulation.config;

        $("stepCounter").textContent =
            `Step ${currentStep + 1} / ${learningSteps.length}`;

        const progress =
            ((currentStep + 1) / learningSteps.length) * 100;

        $("learningProgressBar").style.width = `${progress}%`;

        $("learningExplanation").innerHTML =
            getStepExplanation(step, config);

        renderNodeTimeline(step, config);

        $("previousStep").disabled = currentStep === 0;

        $("nextStep").disabled =
            currentStep === learningSteps.length - 1;

        if (currentStep === learningSteps.length - 1) {
            stopLearning();
        }
    }

    // ==========================================
    // 11. PLAY / PAUSE / NEXT / PREVIOUS
    // ==========================================

    function stopLearning() {
        if (learningTimer) {
            clearInterval(learningTimer);
            learningTimer = null;
        }

        const playButton = $("playLearning");

        if (playButton) {
            playButton.textContent = "▶ Play";
        }
    }

    $("previousStep")?.addEventListener("click", () => {
        stopLearning();
        renderLearningStep(currentStep - 1);
    });

    $("nextStep")?.addEventListener("click", () => {
        stopLearning();
        renderLearningStep(currentStep + 1);
    });

    $("playLearning")?.addEventListener("click", () => {

        if (!learningSteps.length) {
            alert("Run a simulation first.");
            return;
        }

        if (learningTimer) {
            stopLearning();
            return;
        }

        if (currentStep >= learningSteps.length - 1) {
            renderLearningStep(0);
        }

        $("playLearning").textContent = "Ⅱ Pause";

        learningTimer = setInterval(() => {

            if (currentStep < learningSteps.length - 1) {
                renderLearningStep(currentStep + 1);
            } else {
                stopLearning();
            }

        }, 1200);
    });

    // ==========================================
    // 12. COMPARISON MODE
    // ==========================================

    $("runComparison")?.addEventListener("click", async () => {

        const button = $("runComparison");
        const output = $("comparisonResults");

        try {
            const config = readConfiguration();

            button.disabled = true;
            button.textContent = "Comparing...";

            output.innerHTML = "<p>Running all five algorithms...</p>";

            const results = [];

            for (const algorithm of algorithms) {
                const result = await runAlgorithm(config, algorithm);

                results.push({
                    algorithm,
                    totalMovement: result.totalMovement,
                    averageMovement: result.averageMovement,
                    sequence: result.sequence
                });
            }

            results.sort((a, b) =>
                a.totalMovement - b.totalMovement
            );

            const best = results[0];

            const maximum = Math.max(
                ...results.map(item => item.totalMovement),
                1
            );

            output.innerHTML = `
                <div class="comparison-winner">
                    <span>Lowest Head Movement for This Input</span>
                    <h3>${algorithmName(best.algorithm)}</h3>
                    <strong>${best.totalMovement} cylinders</strong>
                </div>

                <div class="comparison-list">

                    ${results.map((item, index) => `
                        <div class="comparison-card">

                            <div class="comparison-card-heading">
                                <strong>
                                    ${algorithmName(item.algorithm)}
                                </strong>

                                <span>
                                    ${item.totalMovement} cylinders
                                </span>
                            </div>

                            <div class="comparison-bar">
                                <div
                                    class="comparison-bar-fill"
                                    style="width:${item.totalMovement / maximum * 100}%"
                                ></div>
                            </div>

                            <div class="comparison-card-footer">
                                <span>
                                    Average: ${item.averageMovement.toFixed(2)}
                                </span>

                                <span>Rank: #${index + 1}</span>
                            </div>

                            <p>
                                Sequence: ${item.sequence.join(" → ")}
                            </p>

                        </div>
                    `).join("")}

                </div>

                <p class="comparison-note">
                    The lowest head movement is best for this input.
                    Overall performance can also depend on waiting time
                    and fairness.
                </p>
            `;

        } catch (error) {
            console.error("Comparison error:", error);

            output.textContent = error.message;
            alert(error.message);

        } finally {
            button.disabled = false;
            button.textContent = "⇄ Compare All";
        }
    });

});
