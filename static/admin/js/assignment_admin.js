(function () {
    var RESPONSIBLE_SUFFIX = ' (Penanggung Jawab)';

    function getPrimary() {
        return document.getElementById('id_technician');
    }

    function getPrimaryValue() {
        var primary = getPrimary();
        return primary ? primary.value : '';
    }

    function getTeamSelect() {
        return document.getElementById('id_technicians');
    }

    function getFilteredFromSelect() {
        return document.getElementById('id_technicians_from');
    }

    function getFilteredToSelect() {
        return document.getElementById('id_technicians_to');
    }

    function findOptionByValue(selectEl, value) {
        if (!selectEl || !value) {
            return null;
        }
        for (var i = 0; i < selectEl.options.length; i += 1) {
            if (selectEl.options[i].value === value) {
                return selectEl.options[i];
            }
        }
        return null;
    }

    function triggerSelectRefresh(selectEl) {
        if (!selectEl) {
            return;
        }
        // Notify native + enhanced widgets (e.g. Select2) that value changed.
        var evt = new Event('change', { bubbles: true });
        selectEl.dispatchEvent(evt);
    }

    function normalizeOptionText(option) {
        if (!option) {
            return;
        }
        if (!option.dataset.baseText) {
            option.dataset.baseText = option.text.replace(RESPONSIBLE_SUFFIX, '');
        }
        option.text = option.dataset.baseText;
    }

    function decorateResponsibleOption(option) {
        if (!option) {
            return;
        }
        normalizeOptionText(option);
        option.text = option.dataset.baseText + RESPONSIBLE_SUFFIX;
    }

    function refreshResponsibleLabel(selectEl, responsibleValue) {
        if (!selectEl) {
            return;
        }
        for (var i = 0; i < selectEl.options.length; i += 1) {
            var opt = selectEl.options[i];
            normalizeOptionText(opt);
            if (opt.value === responsibleValue) {
                decorateResponsibleOption(opt);
            }
        }
    }

    function ensureResponsibleInNormalSelect(responsibleValue) {
        var team = getTeamSelect();
        if (!team || !responsibleValue) {
            return;
        }
        var changed = false;
        var option = findOptionByValue(team, responsibleValue);
        if (option) {
            if (!option.selected) {
                changed = true;
            }
            option.selected = true;
        }
        refreshResponsibleLabel(team, responsibleValue);
        if (changed) {
            triggerSelectRefresh(team);
        }
    }

    function ensureResponsibleInFilteredSelect(responsibleValue) {
        var fromSelect = getFilteredFromSelect();
        var toSelect = getFilteredToSelect();

        if (!fromSelect || !toSelect || !responsibleValue) {
            return;
        }

        var changed = false;
        var inTo = findOptionByValue(toSelect, responsibleValue);
        if (!inTo) {
            var fromOpt = findOptionByValue(fromSelect, responsibleValue);
            if (fromOpt) {
                var moved = new Option(fromOpt.text, fromOpt.value, true, true);
                moved.dataset.baseText = fromOpt.text.replace(RESPONSIBLE_SUFFIX, '');
                toSelect.add(moved);
                fromSelect.remove(fromOpt.index);
                inTo = moved;
                changed = true;
            }
        }

        if (inTo) {
            if (!inTo.selected) {
                changed = true;
            }
            inTo.selected = true;
        }

        refreshResponsibleLabel(fromSelect, responsibleValue);
        refreshResponsibleLabel(toSelect, responsibleValue);

        if (changed) {
            triggerSelectRefresh(toSelect);
        }
    }

    function syncResponsibleTechnician() {
        var responsibleValue = getPrimaryValue();
        if (!responsibleValue) {
            return;
        }
        ensureResponsibleInNormalSelect(responsibleValue);
        ensureResponsibleInFilteredSelect(responsibleValue);
    }

    function keepPrimaryInTeam() {
        syncResponsibleTechnician();
    }

    function init() {
        var primary = getPrimary();
        var team = getTeamSelect();
        var filteredFrom = getFilteredFromSelect();
        var filteredTo = getFilteredToSelect();
        var form = document.querySelector('form');

        if (!form) {
            return;
        }

        if (!primary) {
            return;
        }

        syncResponsibleTechnician();

        primary.addEventListener('change', syncResponsibleTechnician);
        if (team) {
            team.addEventListener('change', keepPrimaryInTeam);
        }
        if (filteredFrom) {
            filteredFrom.addEventListener('change', keepPrimaryInTeam);
        }
        if (filteredTo) {
            filteredTo.addEventListener('change', keepPrimaryInTeam);
        }

        // Keep value locked even after Django admin add/remove widget actions.
        document.addEventListener('click', function () {
            window.setTimeout(syncResponsibleTechnician, 0);
        });

        // Extra safety: some admin widgets mutate DOM asynchronously.
        window.setTimeout(syncResponsibleTechnician, 100);
        window.setTimeout(syncResponsibleTechnician, 300);

        form.addEventListener('submit', syncResponsibleTechnician);
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();
