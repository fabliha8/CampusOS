
// ======================================================
// CampusOS - FILE EXPLORER + FILE ALLOCATION SIMULATOR
// ======================================================


// ======================================================
// PART 1: FILE EXPLORER
// ======================================================

let navigationStack = [];

const folderList = document.getElementById("folder-list");
const fileList = document.getElementById("file-list");
const explorerMessage = document.getElementById("explorer-message");
const explorerPath = document.getElementById("explorer-path");
const backButton = document.getElementById("back-button");

const fsStudents = document.getElementById("fs-students");
const fsFolders = document.getElementById("fs-folders");
const fsFiles = document.getElementById("fs-files");


function showExplorerMessage(message, isError = false) {
    if (!explorerMessage) return;

    explorerMessage.textContent = message;
    explorerMessage.classList.toggle("is-error", Boolean(isError));
    explorerMessage.classList.toggle("is-success", Boolean(message) && !isError);
}


function updateNavigation() {
    if (explorerPath) {
        explorerPath.textContent =
            navigationStack.length === 0
                ? "All Student Workspaces"
                : navigationStack.map(item => item.name).join(" / ");
    }

    if (backButton) {
        backButton.disabled = navigationStack.length === 0;
    }
}


// ======================================================
// LOAD SUMMARY
// ======================================================

async function loadFilesystemSummary() {
    try {
        const response = await fetch("/api/filesystem/summary");
        const result = await response.json();

        if (!response.ok || !result.success) {
            throw new Error(result.message || "Unable to load summary.");
        }

        const summary = result.summary || {};

        if (fsStudents) fsStudents.textContent = summary.students ?? 0;
        if (fsFolders) fsFolders.textContent = summary.folders ?? 0;
        if (fsFiles) fsFiles.textContent = summary.files ?? 0;

    } catch (error) {
        console.error("Filesystem summary error:", error);
    }
}


// ======================================================
// LOAD ROOT DIRECTORIES
// ======================================================

async function loadRootDirectories() {
    if (!folderList) return;

    folderList.innerHTML = "";
    if (fileList) fileList.innerHTML = "";

    showExplorerMessage("Loading directories...");

    navigationStack = [];
    updateNavigation();

    try {
        const response = await fetch("/api/filesystem/roots");
        const result = await response.json();

        if (!response.ok || !result.success) {
            throw new Error(result.message || "Unable to load directories.");
        }

        const directories = result.directories || [];

        if (directories.length === 0) {
            showExplorerMessage("No student workspaces found.");
            return;
        }

        directories.forEach(directory => {
            folderList.appendChild(createFolderCard(directory));
        });

        showExplorerMessage("");

    } catch (error) {
        console.error("Root directory error:", error);
        showExplorerMessage(error.message, true);
    }
}


// ======================================================
// CREATE FOLDER CARD
// ======================================================

function createFolderCard(directory) {
    const card = document.createElement("div");
    card.className = "folder-card";
    card.style.cursor = "pointer";

    const icon = document.createElement("div");
    icon.className = "folder-icon";
    icon.textContent = "▰";

    const name = document.createElement("div");
    name.className = "folder-name";
    name.textContent = directory.directory_name || "Unnamed Folder";

    const details = document.createElement("div");
    details.className = "folder-details";

    details.textContent = directory.student_code
        ? `${directory.student_code} | ${directory.full_name || ""}`
        : "Course Directory";

    card.append(icon, name, details);

    card.addEventListener("click", () => openDirectory(directory));

    return card;
}


// ======================================================
// OPEN DIRECTORY
// ======================================================

async function openDirectory(directory) {
    if (!directory || directory.directory_id === undefined) {
        console.error("Invalid directory:", directory);
        return;
    }

    navigationStack.push({
        id: directory.directory_id,
        name: directory.directory_name || "Folder"
    });

    await renderCurrentDirectory();
}


// ======================================================
// RENDER CURRENT DIRECTORY
// ======================================================

async function renderCurrentDirectory() {
    if (navigationStack.length === 0) {
        await loadRootDirectories();
        return;
    }

    const currentDirectory =
        navigationStack[navigationStack.length - 1];

    updateNavigation();

    if (folderList) folderList.innerHTML = "";
    if (fileList) fileList.innerHTML = "";

    showExplorerMessage("Loading directory contents...");

    try {
        const response = await fetch(
            `/api/filesystem/directories/${currentDirectory.id}`
        );

        const result = await response.json();

        if (!response.ok || !result.success) {
            throw new Error(result.message || "Unable to load directory.");
        }

        const directories =
            result.directories || result.folders || [];

        const files = result.files || [];

        directories.forEach(directory => {
            if (folderList) {
                folderList.appendChild(createFolderCard(directory));
            }
        });

        renderFiles(files);

        if (directories.length === 0 && files.length === 0) {
            showExplorerMessage("This folder is empty.");
        } else {
            showExplorerMessage("");
        }

    } catch (error) {
        console.error("Directory loading error:", error);
        showExplorerMessage(error.message, true);
    }
}


// ======================================================
// RENDER FILES
// ======================================================

// ======================================================
// RENDER FILES
// ======================================================

function renderFiles(files) {
    if (!fileList) return;

    fileList.innerHTML = "";

    if (!files || files.length === 0) {
        const row = document.createElement("tr");
        const cell = document.createElement("td");

        cell.colSpan = 5;
        cell.textContent = "No files in this directory.";
        cell.style.textAlign = "center";

        row.appendChild(cell);
        fileList.appendChild(row);
        return;
    }

    files.forEach(file => {
        const row = document.createElement("tr");

        const nameCell = document.createElement("td");
        nameCell.textContent = file.file_name || "Unnamed File";

        const sizeCell = document.createElement("td");
        sizeCell.textContent = file.file_size_blocks ?? 0;

        const allocationCell = document.createElement("td");
        allocationCell.textContent = file.allocation_type || "-";

        const blockCell = document.createElement("td");
        blockCell.textContent =
            file.starting_block !== null &&
            file.starting_block !== undefined
                ? file.starting_block
                : "-";

        const actionCell = document.createElement("td");

        // DETAILS BUTTON
        const detailsButton = document.createElement("button");

        detailsButton.type = "button";
        detailsButton.textContent = "Details";
        detailsButton.className = "btn btn-secondary btn-sm";
        detailsButton.style.marginRight = "5px";

        if (!file.file_id) {
            detailsButton.disabled = true;
        } else {
            detailsButton.addEventListener("click", () => {
                showFileDetails(file.file_id);
            });
        }

        // RENAME / MOVE BUTTON
        const editButton = document.createElement("button");
        editButton.type = "button";
        editButton.textContent = "Rename / Move";
        editButton.className = "btn btn-secondary btn-sm";
        editButton.style.marginRight = "5px";
        if (!file.file_id) {
            editButton.disabled = true;
        } else {
            editButton.addEventListener("click", async () => {
                const newName = prompt("File name:", file.file_name || "");
                if (newName === null || !newName.trim()) return;
                const target = prompt("Destination directory ID (leave blank to keep current folder):", "");
                if (target === null) return;
                const payload = {file_name: newName.trim()};
                if (target.trim()) payload.directory_id = Number(target.trim());
                try {
                    const response = await fetch(`/api/filesystem/files/${file.file_id}`, {
                        method: "PATCH",
                        headers: {"Content-Type": "application/json"},
                        body: JSON.stringify(payload)
                    });
                    const result = await response.json();
                    if (!response.ok || !result.success) throw new Error(result.message || "Unable to update file.");
                    showExplorerMessage("File updated successfully.");
                    renderCurrentDirectory();
                } catch (error) { showExplorerMessage(error.message, true); }
            });
        }

        // FREE BUTTON
        const freeButton = document.createElement("button");

        freeButton.type = "button";
        freeButton.textContent = "Free";
        freeButton.className = "btn btn-danger btn-sm";

        if (!file.file_id) {
            freeButton.disabled = true;
            freeButton.title = "File ID is unavailable.";
        } else {
            freeButton.addEventListener("click", () => {
                freeFileBlocks(file.file_id, file.file_name);
            });
        }

        actionCell.append(detailsButton, editButton, freeButton);

        row.append(
            nameCell,
            sizeCell,
            allocationCell,
            blockCell,
            actionCell
        );

        fileList.appendChild(row);
    });
}

function renderCylinderVisualization(mapping) {
    const container = document.getElementById(
        "cylinder-visualization"
    );

    if (!container) {
        console.error("Cylinder visualization container not found.");
        return;
    }

    container.innerHTML = "";

    const totalBlocks = 200;
    const blocksPerCylinder = 10;
    const totalCylinders = 20;

    const selectedBlocks = new Set(
        (mapping || []).map(item => Number(item.block))
    );

    const usedCylinders = new Set(
        (mapping || []).map(item => Number(item.cylinder))
    );

    // Summary
    const summary = document.createElement("div");
    summary.className = "cylinder-summary";
    summary.innerHTML = `
        <span><small>Total blocks</small><strong>${totalBlocks}</strong></span>
        <span><small>Total cylinders</small><strong>${totalCylinders}</strong></span>
        <span><small>Selected file blocks</small><strong>${selectedBlocks.size}</strong></span>
        <span><small>Occupied cylinders</small><strong>${usedCylinders.size}</strong></span>
    `;

    container.appendChild(summary);

    // Main cylinder grid
    const cylinderGrid = document.createElement("div");

    cylinderGrid.className = "cylinder-grid";

    for (let cylinder = 0; cylinder < totalCylinders; cylinder++) {

        const cylinderBox = document.createElement("div");

        cylinderBox.className = "cylinder-card";
        if (usedCylinders.has(cylinder)) cylinderBox.classList.add("has-selection");

        const startBlock = cylinder * blocksPerCylinder;
        const endBlock = startBlock + blocksPerCylinder - 1;

        // Cylinder heading
        const heading = document.createElement("div");

        heading.className = "cylinder-card-title";

        heading.textContent =
            `Cylinder ${cylinder} (Blocks ${startBlock}-${endBlock})`;

        cylinderBox.appendChild(heading);

        // Block grid
        const blockGrid = document.createElement("div");

        blockGrid.className = "cylinder-block-grid";

        for (let i = startBlock; i <= endBlock; i++) {

            const block = document.createElement("div");

            block.textContent = i;

            block.className = "cylinder-block";
            if (selectedBlocks.has(i)) {
                block.classList.add("is-selected");
                block.title = `Block ${i} - Allocated to selected file`;
            } else {
                block.title = `Block ${i}`;
            }

            blockGrid.appendChild(block);
        }

        cylinderBox.appendChild(blockGrid);

        cylinderGrid.appendChild(cylinderBox);
    }

    container.appendChild(cylinderGrid);
}

// ======================================================
// FILE DETAILS AND BLOCK TO CYLINDER MAPPING
// ======================================================

async function showFileDetails(fileId) {

    const detailsSection =
        document.getElementById("file-details-section");

    const fileNameElement =
        document.getElementById("file-details-name");

    const allocationElement =
        document.getElementById("details-allocation");

    const totalBlocksElement =
        document.getElementById("details-total-blocks");

    const totalCylindersElement =
        document.getElementById("details-total-cylinders");

    const mappingTable =
        document.getElementById("file-mapping-table");

    if (
        !detailsSection ||
        !fileNameElement ||
        !allocationElement ||
        !totalBlocksElement ||
        !totalCylindersElement ||
        !mappingTable
    ) {
        console.error("File details HTML elements not found.");
        return;
    }

    detailsSection.hidden = false;

    fileNameElement.textContent = "Loading file details...";

    mappingTable.innerHTML = `
        <tr>
            <td colspan="2">Loading mapping...</td>
        </tr>
    `;

    try {
        const response = await fetch(
            `/api/filesystem/files/${fileId}`
        );

        const result = await response.json();

        if (!response.ok) {
            throw new Error(
                result.message || "Unable to load file details."
            );
        }

        const file = result.file;
        const blockMapping = result.block_mapping;

        if (!file) {
            throw new Error("File information not found.");
        }

        // FILE INFORMATION
        fileNameElement.textContent =
            `File: ${file.file_name || "Unnamed File"}`;

        allocationElement.textContent =
            file.allocation_type || "-";

        // MAPPING INFORMATION
        const mapping = blockMapping?.mapping || [];

        renderCylinderVisualization(mapping);

        totalBlocksElement.textContent =
            blockMapping?.total_blocks ?? mapping.length;

        totalCylindersElement.textContent =
            blockMapping?.unique_cylinders?.length ?? 0;

        mappingTable.innerHTML = "";

        if (mapping.length === 0) {

            const row = document.createElement("tr");
            const cell = document.createElement("td");

            cell.colSpan = 2;
            cell.textContent =
                "No mapping information available.";

            row.appendChild(cell);
            mappingTable.appendChild(row);

        } else {

            mapping.forEach(item => {

                const row = document.createElement("tr");

                const blockCell = document.createElement("td");
                blockCell.textContent = item.block;

                const cylinderCell = document.createElement("td");
                cylinderCell.textContent = item.cylinder;

                row.append(blockCell, cylinderCell);

                mappingTable.appendChild(row);
            });
        }

        // SCROLL TO DETAILS
        detailsSection.scrollIntoView({
            behavior: "smooth",
            block: "start"
        });

    } catch (error) {

        console.error("File details error:", error);

        fileNameElement.textContent =
            "Unable to load file details.";

        mappingTable.innerHTML = "";

        const row = document.createElement("tr");
        const cell = document.createElement("td");

        cell.colSpan = 2;
        cell.textContent = error.message;

        row.appendChild(cell);
        mappingTable.appendChild(row);
    }
}


// ======================================================
// CLOSE FILE DETAILS
// ======================================================

const closeFileDetailsButton =
    document.getElementById("close-file-details");

if (closeFileDetailsButton) {

    closeFileDetailsButton.addEventListener("click", () => {

        const detailsSection =
            document.getElementById("file-details-section");

        if (detailsSection) {
            detailsSection.hidden = true;
        }
    });
}

// ======================================================
// FREE FILE BLOCKS
// ======================================================

async function freeFileBlocks(fileId, fileName) {
    const confirmed = window.confirm(
        `Delete "${fileName}" and release its allocated blocks?`
    );

    if (!confirmed) return;

    stopSimulationAutoPlay();

    showExplorerMessage("Releasing file blocks...");

    try {
        const response = await fetch(
            `/api/filesystem/files/${fileId}`,
            { method: "DELETE" }
        );

        const result = await response.json();

        if (!response.ok || !result.success) {
            throw new Error(result.message || "Unable to release blocks.");
        }

        await renderCurrentDirectory();
        await loadFilesystemSummary();
        await refreshDiskState();

        showExplorerMessage(
            `"${fileName}" deleted. Its blocks are now free.`
        );

        showSimulationMessage(
            `Blocks released successfully for ${fileName}.`
        );

    } catch (error) {
        console.error("Free blocks error:", error);
        showExplorerMessage(error.message, true);
        showSimulationMessage(error.message, true);
    }
}


// ======================================================
// BACK BUTTON
// ======================================================

if (backButton) {
    backButton.addEventListener("click", async () => {
        if (navigationStack.length > 0) {
            navigationStack.pop();
        }

        if (navigationStack.length === 0) {
            await loadRootDirectories();
        } else {
            await renderCurrentDirectory();
        }

        updateNavigation();
    });
}


// ======================================================
// PART 2: SIMULATOR STATE
// ======================================================

let allocationPreview = null;
let allocationSteps = [];
let currentSimulationStep = -1;
let simulationInterval = null;


// ======================================================
// SIMULATOR DOM ELEMENTS
// ======================================================

const simFileName = document.getElementById("simFileName");
const simFileSize = document.getElementById("simFileSize");
const simAllocationType = document.getElementById("simAllocationType");

const generateSimulationBtn =
    document.getElementById("generateSimulationBtn");

const startSimulationBtn =
    document.getElementById("startSimulationBtn");

const nextSimulationBtn =
    document.getElementById("nextSimulationBtn");

const autoSimulationBtn =
    document.getElementById("autoSimulationBtn");

const pauseSimulationBtn =
    document.getElementById("pauseSimulationBtn");

const resetSimulationBtn =
    document.getElementById("resetSimulationBtn");

const confirmAllocationBtn =
    document.getElementById("confirmAllocationBtn");

const simulationDiskGrid =
    document.getElementById("simulationDiskGrid");

const simulationStepTitle =
    document.getElementById("simulationStepTitle");

const simulationStepDescription =
    document.getElementById("simulationStepDescription");

const simulationBlockInfo =
    document.getElementById("simulationBlockInfo");

const simulationMessage =
    document.getElementById("simulationMessage");

const simTotalBlocks =
    document.getElementById("simTotalBlocks");

const simFreeBlocks =
    document.getElementById("simFreeBlocks");

const simUsedBlocks =
    document.getElementById("simUsedBlocks");

const simCurrentStep =
    document.getElementById("simCurrentStep");

// Structure panel elements
const allocationStructureMessage =
    document.getElementById("allocationStructureMessage");

const linkedStructure =
    document.getElementById("linkedStructure");

const linkedChain =
    document.getElementById("linkedChain");

const linkedChainDescription =
    document.getElementById("linkedChainDescription");

const indexedStructure =
    document.getElementById("indexedStructure");

const indexBlockDescription =
    document.getElementById("indexBlockDescription");

const indexTableBody =
    document.getElementById("indexTableBody");

const contiguousStructure =
    document.getElementById("contiguousStructure");

const contiguousDescription =
    document.getElementById("contiguousDescription");

const contiguousBlockList =
    document.getElementById("contiguousBlockList");


// ======================================================
// SIMULATOR MESSAGES
// ======================================================

function showSimulationMessage(message, isError = false) {
    if (!simulationMessage) return;

    simulationMessage.textContent = message;
    simulationMessage.classList.toggle("is-error", Boolean(isError));
    simulationMessage.classList.toggle("is-success", Boolean(message) && !isError);
}


// ======================================================
// STOP AUTO PLAY
// ======================================================

function stopSimulationAutoPlay() {
    if (simulationInterval !== null) {
        clearInterval(simulationInterval);
        simulationInterval = null;
    }

    if (pauseSimulationBtn) {
        pauseSimulationBtn.disabled = true;
    }
}


// ======================================================
// CURRENT DIRECTORY
// ======================================================

function getSimulationDirectoryId() {
    if (navigationStack.length === 0) return null;

    return navigationStack[navigationStack.length - 1].id;
}


// ======================================================
// RESET STRUCTURE PANELS
// ======================================================

function resetStructurePanels(message) {
    if (linkedStructure) linkedStructure.hidden = true;
    if (indexedStructure) indexedStructure.hidden = true;
    if (contiguousStructure) contiguousStructure.hidden = true;

    if (linkedChain) linkedChain.innerHTML = "";
    if (indexTableBody) indexTableBody.innerHTML = "";
    if (contiguousBlockList) contiguousBlockList.innerHTML = "";

    if (allocationStructureMessage) {
        allocationStructureMessage.textContent =
            message || "No allocation structure available.";
    }
}


// ======================================================
// BUILD ALLOCATION STEPS
// ======================================================

function buildAllocationSteps(allocation, selectedMethod) {
    const steps = [];

    if (!allocation) return steps;

    const method =
        allocation.allocation_type || selectedMethod;

    // CONTIGUOUS
    if (method === "contiguous") {
        const blocks =
            allocation.data_blocks || allocation.blocks || [];

        blocks.forEach((block, index) => {
            steps.push({
                block,
                type: "data",
                title: `Step ${index + 1}: Allocate Block ${block}`,
                description:
                    `Block ${block} is allocated to the file. ` +
                    "Contiguous allocation stores file blocks in consecutive locations.",
                info: `Data Block: ${block} | File Position: ${index + 1}`
            });
        });
    }

    // LINKED
    else if (method === "linked") {
        const links = allocation.next_links || [];

        links.forEach((link, index) => {
            const blockNumber =
                typeof link === "object" ? link.block : link;

            const nextBlock =
                typeof link === "object" ? link.next_block : null;

            const nextText =
                nextBlock === null || nextBlock === undefined
                    ? "NULL (EOF)"
                    : nextBlock;

            steps.push({
                block: blockNumber,
                type: "data",
                title: `Step ${index + 1}: Allocate Block ${blockNumber}`,
                description:
                    `Block ${blockNumber} is allocated. ` +
                    `Its pointer refers to ${nextText}.`,
                info: `${blockNumber} → ${nextText}`
            });
        });
    }

    // INDEXED
    else if (method === "indexed") {
        if (allocation.index_block !== undefined &&
            allocation.index_block !== null) {

            steps.push({
                block: allocation.index_block,
                type: "index",
                title: "Step 1: Allocate Index Block",
                description:
                    `Block ${allocation.index_block} is reserved as the index block. ` +
                    "It stores the addresses of all file data blocks.",
                info: `Index Block: ${allocation.index_block}`
            });
        }

        const entries = allocation.index_entries || [];

        entries.forEach((entry, index) => {
            const dataBlock =
                typeof entry === "object"
                    ? entry.data_block
                    : entry;

            steps.push({
                block: dataBlock,
                type: "data",
                title: `Step ${index + 2}: Allocate Data Block ${dataBlock}`,
                description:
                    `Data block ${dataBlock} is allocated. ` +
                    `Index block ${allocation.index_block} contains its address.`,
                info:
                    `Index Block ${allocation.index_block} → Data Block ${dataBlock}`
            });
        });
    }

    return steps;
}


// ======================================================
// RENDER LINKED STRUCTURE
// ======================================================

function renderLinkedStructure(allocation) {
    if (!linkedStructure || !linkedChain) return;

    linkedStructure.hidden = false;

    const links = allocation.next_links || [];

    linkedChain.innerHTML = "";

    links.forEach((link, index) => {
        const blockNumber =
            typeof link === "object" ? link.block : link;

        const nextBlock =
            typeof link === "object" ? link.next_block : null;

        const node = document.createElement("div");
        node.className = "linked-node";
        node.textContent = `Block ${blockNumber}`;

        linkedChain.appendChild(node);

        const arrow = document.createElement("div");
        arrow.className = "linked-arrow";
        arrow.textContent =
            nextBlock === null || nextBlock === undefined
                ? "→ NULL"
                : "→";

        linkedChain.appendChild(arrow);
    });

    if (linkedChainDescription) {
        linkedChainDescription.textContent =
            "Each block stores a pointer to the next block. " +
            "The last block points to NULL (End of File).";
    }
}


// ======================================================
// RENDER INDEXED STRUCTURE
// ======================================================

function renderIndexedStructure(allocation) {
    if (!indexedStructure || !indexTableBody) return;

    indexedStructure.hidden = false;

    if (indexBlockDescription) {
        indexBlockDescription.textContent =
            `Index Block: ${allocation.index_block}. ` +
            "This block stores the addresses of the file's data blocks.";
    }

    indexTableBody.innerHTML = "";

    const entries = allocation.index_entries || [];

    entries.forEach((entry, index) => {
        const position =
            typeof entry === "object"
                ? entry.index_position
                : index;

        const dataBlock =
            typeof entry === "object"
                ? entry.data_block
                : entry;

        const row = document.createElement("tr");

        const positionCell = document.createElement("td");
        positionCell.textContent = position;

        const blockCell = document.createElement("td");
        blockCell.textContent = dataBlock;

        row.append(positionCell, blockCell);
        indexTableBody.appendChild(row);
    });
}


// ======================================================
// RENDER CONTIGUOUS STRUCTURE
// ======================================================

function renderContiguousStructure(allocation) {
    if (!contiguousStructure || !contiguousBlockList) return;

    contiguousStructure.hidden = false;

    const blocks =
        allocation.data_blocks || allocation.blocks || [];

    if (contiguousDescription) {
        contiguousDescription.textContent =
            `Starting block: ${allocation.starting_block}. ` +
            `Total data blocks: ${blocks.length}. ` +
            "All blocks are stored in consecutive disk locations.";
    }

    contiguousBlockList.innerHTML = "";

    blocks.forEach((block, index) => {
        const item = document.createElement("span");
        item.className = "contiguous-block";
        item.textContent = `Block ${block}`;
        contiguousBlockList.appendChild(item);

        if (index < blocks.length - 1) {
            const arrow = document.createElement("span");
            arrow.className = "contiguous-arrow";
            arrow.textContent = "→";
            contiguousBlockList.appendChild(arrow);
        }
    });
}


// ======================================================
// RENDER ALLOCATION STRUCTURE
// ======================================================

function renderAllocationStructure(allocation, selectedMethod) {
    resetStructurePanels("");

    if (!allocation) {
        resetStructurePanels("No allocation structure available.");
        return;
    }

    const method =
        allocation.allocation_type || selectedMethod;

    if (method === "linked") {
        renderLinkedStructure(allocation);

        if (allocationStructureMessage) {
            allocationStructureMessage.textContent =
                "Linked allocation connects non-consecutive blocks using pointers.";
        }
    }

    else if (method === "indexed") {
        renderIndexedStructure(allocation);

        if (allocationStructureMessage) {
            allocationStructureMessage.textContent =
                "Indexed allocation uses one index block to store all data block addresses.";
        }
    }

    else if (method === "contiguous") {
        renderContiguousStructure(allocation);

        if (allocationStructureMessage) {
            allocationStructureMessage.textContent =
                "Contiguous allocation stores all file blocks consecutively.";
        }
    }
}


// ======================================================
// RENDER DISK GRID
// ======================================================

function renderSimulationDisk() {
    if (!allocationPreview || !simulationDiskGrid) return;

    simulationDiskGrid.innerHTML = "";

    const diskBlocks = allocationPreview.disk_blocks || [];

    const revealedBlocks = new Map();

    allocationSteps.forEach((step, index) => {
        if (index <= currentSimulationStep) {
            revealedBlocks.set(step.block, step.type);
        }
    });

    const currentMethod =
        allocationPreview.allocation?.allocation_type ||
        allocationPreview.allocation_type;

    const currentStep = allocationSteps[currentSimulationStep];

    diskBlocks.forEach(block => {
        const cell = document.createElement("div");

        cell.className = "disk-block";
        cell.textContent = block.block_number;

        const previewType = revealedBlocks.get(block.block_number);

        // PERMANENT DATABASE ALLOCATION
        if (block.block_type !== "free") {
            cell.classList.add("existing-block");

            if (block.allocation_type) {
                cell.classList.add(
                    `method-${block.allocation_type}`
                );
            }

            if (block.block_type === "index") {
                cell.classList.add("index-block");
            }
        }

        // TEMPORARY PREVIEW
        if (previewType !== undefined) {
            if (previewType === "index") {
                cell.classList.add("index-block");
            } else {
                cell.classList.add(`method-${currentMethod}`);
            }

            cell.classList.add("allocated");
        }

        // CURRENT STEP
        if (
            currentStep &&
            currentStep.block === block.block_number
        ) {
            cell.classList.add("current-step");
        }

        const status =
            previewType !== undefined
                ? "Preview allocation"
                : block.block_type;

        cell.title =
            `Block: ${block.block_number}\n` +
            `Status: ${status}\n` +
            `Saved Method: ${block.allocation_type || "None"}`;

        simulationDiskGrid.appendChild(cell);
    });
}


// ======================================================
// UPDATE DISK STATISTICS
// ======================================================

function updateSimulationStats() {
    if (!allocationPreview) return;

    if (simTotalBlocks) {
        simTotalBlocks.textContent =
            allocationPreview.total_blocks ?? 200;
    }

    if (simFreeBlocks) {
        simFreeBlocks.textContent =
            allocationPreview.free_count ?? 0;
    }

    if (simUsedBlocks) {
        simUsedBlocks.textContent =
            allocationPreview.used_count ?? 0;
    }

    if (simCurrentStep) {
        simCurrentStep.textContent =
            currentSimulationStep < 0
                ? `0/${allocationSteps.length}`
                : `${currentSimulationStep + 1}/${allocationSteps.length}`;
    }
}


// ======================================================
// REFRESH PERMANENT DISK STATE
// Uses GET /api/filesystem/disk
// ======================================================

async function refreshDiskState() {
    try {
        const response = await fetch("/api/filesystem/disk");
        const result = await response.json();

        if (!response.ok || !result.success) {
            throw new Error(result.message || "Unable to refresh disk.");
        }

        stopSimulationAutoPlay();

        // Keep only permanent disk information
        allocationPreview = {
            total_blocks: result.total_blocks,
            free_count: result.free_count,
            used_count: result.used_count,
            disk_blocks: result.disk_blocks || result.blocks || [],
            allocation: null
        };

        allocationSteps = [];
        currentSimulationStep = -1;

        renderSimulationDisk();
        updateSimulationStats();

        if (simCurrentStep) {
            simCurrentStep.textContent = "0/0";
        }

    } catch (error) {
        console.error("Disk refresh error:", error);
        showSimulationMessage(
            "Disk refresh failed: " + error.message,
            true
        );
    }
}


// ======================================================
// GENERATE SIMULATION
// ======================================================

async function generateAllocationSimulation() {
    stopSimulationAutoPlay();

    if (
        !simFileName ||
        !simFileSize ||
        !simAllocationType ||
        !simulationDiskGrid
    ) {
        console.error("Simulator HTML elements are missing.");
        return;
    }

    const fileName = simFileName.value.trim();
    const fileSize = Number(simFileSize.value);
    const allocationType = simAllocationType.value;

    if (!fileName) {
        showSimulationMessage("Please enter a file name.", true);
        simFileName.focus();
        return;
    }

    if (
        !Number.isInteger(fileSize) ||
        fileSize <= 0 ||
        fileSize > 200
    ) {
        showSimulationMessage(
            "Enter a valid file size between 1 and 200.",
            true
        );
        return;
    }

    const directoryId = getSimulationDirectoryId();

    if (directoryId === null || directoryId === undefined) {
        showSimulationMessage(
            "Please open a student or course directory first.",
            true
        );
        return;
    }

    if (generateSimulationBtn) {
        generateSimulationBtn.disabled = true;
    }

    if (confirmAllocationBtn) {
        confirmAllocationBtn.disabled = true;
    }

    if (simulationDiskGrid) {
        simulationDiskGrid.innerHTML = "";
    }

    resetStructurePanels(
        "Generating allocation structure..."
    );

    showSimulationMessage("Generating allocation preview...");

    try {
        const response = await fetch(
            "/api/filesystem/simulation/preview",
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    file_size_blocks: fileSize,
                    allocation_type: allocationType
                })
            }
        );

        const result = await response.json();

        if (!response.ok || !result.success) {
            throw new Error(result.message || "Simulation failed.");
        }

        allocationPreview = result;

        allocationSteps = buildAllocationSteps(
            result.allocation,
            allocationType
        );

        if (allocationSteps.length === 0) {
            throw new Error("No allocation steps were returned.");
        }

        currentSimulationStep = -1;

        renderAllocationStructure(
            result.allocation,
            allocationType
        );

        renderSimulationDisk();
        updateSimulationStats();

        if (simulationStepTitle) {
            simulationStepTitle.textContent = "Simulation Starting...";
        }

        if (simulationStepDescription) {
            simulationStepDescription.textContent =
                `File: ${fileName}. Method: ${allocationType}. ` +
                "The automatic allocation animation will begin.";
        }

        if (simulationBlockInfo) {
            const blocks = result.allocation.blocks || [];
            simulationBlockInfo.textContent =
                `Selected blocks: ${blocks.join(", ")}`;
        }

        if (startSimulationBtn) {
            startSimulationBtn.disabled = false;
        }

        if (nextSimulationBtn) {
            nextSimulationBtn.disabled = false;
        }

        if (autoSimulationBtn) {
            autoSimulationBtn.disabled = false;
        }

        if (resetSimulationBtn) {
            resetSimulationBtn.disabled = false;
        }

        showSimulationMessage(
            "Preview generated. Automatic simulation started."
        );

        autoPlayAllocation();

    } catch (error) {
        console.error("Simulation generation error:", error);

        allocationPreview = null;
        allocationSteps = [];
        currentSimulationStep = -1;

        if (simulationDiskGrid) {
            simulationDiskGrid.innerHTML = "";
        }

        resetStructurePanels(
            "Allocation structure could not be generated."
        );

        if (simulationStepTitle) {
            simulationStepTitle.textContent = "Simulation Failed";
        }

        if (simulationStepDescription) {
            simulationStepDescription.textContent = error.message;
        }

        if (startSimulationBtn) startSimulationBtn.disabled = true;
        if (nextSimulationBtn) nextSimulationBtn.disabled = true;
        if (autoSimulationBtn) autoSimulationBtn.disabled = true;
        if (confirmAllocationBtn) confirmAllocationBtn.disabled = true;

        showSimulationMessage(error.message, true);

        // Reload permanent disk state after failed preview
        await refreshDiskState();

    } finally {
        if (generateSimulationBtn) {
            generateSimulationBtn.disabled = false;
        }
    }
}


// ======================================================
// NEXT STEP
// ======================================================

function nextAllocationStep() {
    if (!allocationPreview || allocationSteps.length === 0) return;

    stopSimulationAutoPlay();

    if (currentSimulationStep >= allocationSteps.length - 1) {
        showSimulationMessage("Simulation is already complete.");
        return;
    }

    currentSimulationStep++;
    displayCurrentSimulationStep();
}


// ======================================================
// DISPLAY CURRENT STEP
// ======================================================

function displayCurrentSimulationStep() {
    const step = allocationSteps[currentSimulationStep];

    if (!step) return;

    if (simulationStepTitle) {
        simulationStepTitle.textContent = step.title;
    }

    if (simulationStepDescription) {
        simulationStepDescription.textContent = step.description;
    }

    if (simulationBlockInfo) {
        simulationBlockInfo.textContent = step.info;
    }

    renderSimulationDisk();
    updateSimulationStats();

    if (currentSimulationStep === allocationSteps.length - 1) {
        stopSimulationAutoPlay();

        if (confirmAllocationBtn) {
            confirmAllocationBtn.disabled = false;
        }

        if (startSimulationBtn) startSimulationBtn.disabled = false;
        if (nextSimulationBtn) nextSimulationBtn.disabled = true;
        if (autoSimulationBtn) autoSimulationBtn.disabled = true;

        showSimulationMessage(
            "Simulation completed. Confirm and save to permanently allocate blocks."
        );

    } else {
        if (nextSimulationBtn) nextSimulationBtn.disabled = false;
        if (autoSimulationBtn) autoSimulationBtn.disabled = false;
    }
}


// ======================================================
// START / RESTART
// ======================================================

function startAllocationSimulation() {
    if (!allocationPreview || allocationSteps.length === 0) return;

    stopSimulationAutoPlay();

    currentSimulationStep = -1;

    renderSimulationDisk();
    updateSimulationStats();

    if (confirmAllocationBtn) {
        confirmAllocationBtn.disabled = true;
    }

    autoPlayAllocation();
}


// ======================================================
// AUTOMATIC PLAY
// ======================================================

function autoPlayAllocation() {
    if (!allocationPreview || allocationSteps.length === 0) return;

    stopSimulationAutoPlay();

    if (currentSimulationStep >= allocationSteps.length - 1) {
        currentSimulationStep = -1;
        renderSimulationDisk();
        updateSimulationStats();
    }

    if (autoSimulationBtn) {
        autoSimulationBtn.disabled = true;
    }

    if (startSimulationBtn) {
        startSimulationBtn.disabled = true;
    }

    if (pauseSimulationBtn) {
        pauseSimulationBtn.disabled = false;
    }

    if (confirmAllocationBtn) {
        confirmAllocationBtn.disabled = true;
    }

    showSimulationMessage("Automatic allocation animation is running...");

    simulationInterval = setInterval(() => {
        if (currentSimulationStep >= allocationSteps.length - 1) {
            stopSimulationAutoPlay();
            return;
        }

        currentSimulationStep++;
        displayCurrentSimulationStep();

    }, 700);
}


// ======================================================
// PAUSE
// ======================================================

function pauseAllocationSimulation() {
    stopSimulationAutoPlay();

    if (currentSimulationStep < allocationSteps.length - 1) {
        if (autoSimulationBtn) {
            autoSimulationBtn.disabled = false;
        }

        showSimulationMessage(
            "Simulation paused. Click Auto Play to continue."
        );
    }
}


// ======================================================
// RESET TEMPORARY PREVIEW
// ======================================================

function resetAllocationSimulation() {
    stopSimulationAutoPlay();

    currentSimulationStep = -1;

    renderSimulationDisk();
    updateSimulationStats();

    if (simulationStepTitle) {
        simulationStepTitle.textContent = "Simulation Reset";
    }

    if (simulationStepDescription) {
        simulationStepDescription.textContent =
            "Temporary animation reset. Previously saved allocations remain unchanged.";
    }

    if (simulationBlockInfo) {
        simulationBlockInfo.textContent = "";
    }

    if (startSimulationBtn) startSimulationBtn.disabled = false;
    if (nextSimulationBtn) nextSimulationBtn.disabled = false;
    if (autoSimulationBtn) autoSimulationBtn.disabled = false;

    if (confirmAllocationBtn) {
        confirmAllocationBtn.disabled = true;
    }

    showSimulationMessage(
        "Preview reset. Previously allocated database blocks are preserved."
    );
}


// ======================================================
// CONFIRM AND SAVE
// ======================================================

async function confirmAllocation() {
    if (!allocationPreview) return;

    if (currentSimulationStep !== allocationSteps.length - 1) {
        showSimulationMessage(
            "Complete the simulation before saving.",
            true
        );
        return;
    }

    const directoryId = getSimulationDirectoryId();

    if (directoryId === null || directoryId === undefined) {
        showSimulationMessage("Please select a directory first.", true);
        return;
    }

    const fileName = simFileName.value.trim();
    const fileSize = Number(simFileSize.value);
    const allocationType = simAllocationType.value;

    if (!fileName) {
        showSimulationMessage("File name is required.", true);
        return;
    }

    if (confirmAllocationBtn) {
        confirmAllocationBtn.disabled = true;
    }

    stopSimulationAutoPlay();

    showSimulationMessage("Saving file and allocating disk blocks...");

    try {
        const response = await fetch(
            "/api/filesystem/files",
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    directory_id: directoryId,
                    file_name: fileName,
                    file_size_blocks: fileSize,
                    allocation_type: allocationType
                })
            }
        );

        const result = await response.json();

        if (!response.ok || !result.success) {
            throw new Error(result.message || "Unable to save file.");
        }

        const previewBlocks =
            allocationPreview.allocation?.blocks || [];

        const savedBlocks =
            result.allocation?.blocks || [];

        const sameBlocks =
            previewBlocks.length === savedBlocks.length &&
            previewBlocks.every(
                (block, index) => block === savedBlocks[index]
            );

        if (simulationStepTitle) {
            simulationStepTitle.textContent = "File Saved Successfully";
        }

        if (simulationStepDescription) {
            simulationStepDescription.textContent =
                `${fileName} has been saved using ${allocationType} allocation. ` +
                "Its blocks are now permanently allocated in the database.";
        }

        if (simulationBlockInfo) {
            simulationBlockInfo.textContent =
                `Saved blocks: ${savedBlocks.join(", ")}`;
        }

        if (!sameBlocks) {
            showSimulationMessage(
                "File saved. Disk availability changed after preview, so the database selected a different set of blocks."
            );
        }

        // Clear temporary preview
        allocationSteps = [];
        currentSimulationStep = -1;

        await renderCurrentDirectory();
        await loadFilesystemSummary();
        await refreshDiskState();

        if (startSimulationBtn) startSimulationBtn.disabled = true;
        if (nextSimulationBtn) nextSimulationBtn.disabled = true;
        if (autoSimulationBtn) autoSimulationBtn.disabled = true;
        if (confirmAllocationBtn) confirmAllocationBtn.disabled = true;

        if (sameBlocks) {
            showSimulationMessage(
                "File saved successfully. Preview and database allocation match."
            );
        }

    } catch (error) {
        console.error("File save error:", error);

        if (confirmAllocationBtn) {
            confirmAllocationBtn.disabled = false;
        }

        showSimulationMessage(error.message, true);
    }
}


// ======================================================
// EVENT LISTENERS
// ======================================================

if (generateSimulationBtn) {
    generateSimulationBtn.addEventListener(
        "click",
        generateAllocationSimulation
    );
}

if (startSimulationBtn) {
    startSimulationBtn.addEventListener(
        "click",
        startAllocationSimulation
    );
}

if (nextSimulationBtn) {
    nextSimulationBtn.addEventListener(
        "click",
        nextAllocationStep
    );
}

if (autoSimulationBtn) {
    autoSimulationBtn.addEventListener(
        "click",
        autoPlayAllocation
    );
}

if (pauseSimulationBtn) {
    pauseSimulationBtn.addEventListener(
        "click",
        pauseAllocationSimulation
    );
}

if (resetSimulationBtn) {
    resetSimulationBtn.addEventListener(
        "click",
        resetAllocationSimulation
    );
}

if (confirmAllocationBtn) {
    confirmAllocationBtn.addEventListener(
        "click",
        confirmAllocation
    );
}


// ======================================================
// INITIALIZE CAMPUSOS
// ======================================================

document.addEventListener("DOMContentLoaded", async () => {
    await loadFilesystemSummary();
    await loadRootDirectories();
    await refreshDiskState();

    console.log(
        "CampusOS File Explorer and Allocation Simulator loaded successfully!"
    );
});
