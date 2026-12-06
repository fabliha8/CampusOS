
document.addEventListener("DOMContentLoaded", function () {

    const mappingForm = document.getElementById("mappingForm");
    const blockInput = document.getElementById("blockNumbers");
    const cylinderInput = document.getElementById("blocksPerCylinder");

    const mappingButton = document.getElementById("mappingButton");
    const mappingMessage = document.getElementById("mappingMessage");
    const mappingResults = document.getElementById("mappingResults");

    const totalBlocks = document.getElementById("totalBlocks");
    const totalCylinders = document.getElementById("totalCylinders");
    const uniqueCylinderCount = document.getElementById("uniqueCylinderCount");

    const mappingTableBody = document.getElementById("mappingTableBody");
    const cylinderList = document.getElementById("cylinderList");


    function showMessage(message, type) {
        mappingMessage.textContent = message;
        mappingMessage.className = "mapping-message " + type;
    }


    function clearResults() {
        mappingResults.style.display = "none";
        mappingTableBody.innerHTML = "";
        cylinderList.innerHTML = "";
    }


    mappingForm.addEventListener("submit", async function (event) {

        event.preventDefault();

        clearResults();

        const rawBlocks = blockInput.value.trim();
        const blocksPerCylinder = Number(cylinderInput.value);

        if (!rawBlocks) {
            showMessage("Please enter disk block numbers.", "error");
            return;
        }

        const blocks = rawBlocks.split(",").map(value => value.trim());

        if (blocks.some(value => value === "" || !/^\d+$/.test(value))) {
            showMessage(
                "Enter valid block numbers separated by commas.",
                "error"
            );
            return;
        }

        const blockNumbers = blocks.map(Number);

        if (blockNumbers.some(value => !Number.isSafeInteger(value))) {
            showMessage("Block numbers must be valid integers.", "error");
            return;
        }

        if (!Number.isInteger(blocksPerCylinder) || blocksPerCylinder <= 0) {
            showMessage(
                "Blocks per cylinder must be a positive integer.",
                "error"
            );
            return;
        }

        mappingButton.disabled = true;
        mappingButton.textContent = "Mapping...";

        try {

            const response = await fetch("/api/disk/mapping", {
                method: "POST",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify({
                    blocks: blockNumbers,
                    blocks_per_cylinder: blocksPerCylinder
                })
            });

            const data = await response.json();

            if (!response.ok || !data.success) {
                throw new Error(data.error || "Mapping failed.");
            }


            // Update summary

            totalBlocks.textContent = data.total_blocks;
            totalCylinders.textContent = data.total_cylinders;
            uniqueCylinderCount.textContent = data.unique_cylinders.length;


            // Generate mapping table

            data.mapping.forEach(item => {

                const row = document.createElement("tr");

                const blockCell = document.createElement("td");
                blockCell.textContent = item.block;

                const cylinderCell = document.createElement("td");
                cylinderCell.textContent = item.cylinder;

                row.appendChild(blockCell);
                row.appendChild(cylinderCell);

                mappingTableBody.appendChild(row);

            });


            // Generate used cylinder list

            data.unique_cylinders.forEach(cylinder => {

                const cylinderElement = document.createElement("div");

                cylinderElement.className = "cylinder-item";
                cylinderElement.textContent = "Cylinder " + cylinder;

                cylinderList.appendChild(cylinderElement);

            });


            mappingResults.style.display = "block";

            showMessage(
                "Block-to-cylinder mapping completed successfully!",
                "success"
            );

        } catch (error) {

            showMessage(error.message, "error");

        } finally {

            mappingButton.disabled = false;
            mappingButton.textContent = "Map Cylinders";

        }

    });

});
