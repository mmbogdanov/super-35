document.addEventListener("DOMContentLoaded", () => {
    const group = document.querySelector("#videos-group");
    const enabled = document.querySelector("#id_more_videos");
    if (!group || !enabled || !document.querySelector("#id_grid_columns")) return;
    const editor = document.createElement("section");
    editor.id = "grid-editor";
    editor.innerHTML = `
      <div class="toolbar">
        <b>Предпросмотр</b>
        <button type="button" aria-pressed="true" data-view="desktop">Компьютер</button>
        <button type="button" aria-pressed="false" data-view="phone">Телефон</button>
        <button type="button" data-layout="equal">Равные плитки</button>
        <button type="button" data-layout="lead">Первый крупнее</button>
        <button type="button" data-layout="auto">Снять закрепления</button>
      </div>
      <p>Перетащите ролик на другой, чтобы изменить порядок. Кнопки − и + меняют ширину. Для точного размещения задайте строку и колонку в карточке. Нумерация с 1. При перестановке снимаются закрепления перемещённых роликов.</p>
      <div class="stage"><div class="video-layout"><div class="video-matrix"></div></div></div>
      <p role="status"></p><div class="toolbar hidden-videos"></div>`;
    group.before(editor);
    const layout = editor.querySelector(".video-layout");
    const matrix = editor.querySelector(".video-matrix");
    const status = editor.querySelector("[role=status]");
    const setting = name => document.getElementById("id_" + name);
    const field = (row, key) => row.querySelector('[name="' + row.id + '-' + key + '"]');
    const value = (row, key) => field(row, key).value;
    const set = (row, key, val) => { field(row, key).value = val; };
    const number = (row, key) => Number(value(row, key));
    const cols = () => Number(setting("grid_columns").value);
    const rows = () => [...group.querySelectorAll(".inline-related:not(.empty-form)")]
        .filter(row => field(row, "url") && !field(row, "DELETE")?.checked && value(row, "url").trim())
        .sort((a,b) => number(a,"order") - number(b,"order"));
    const visible = () => rows().filter(row => field(row,"visible").checked);
    const unpin = row => { set(row,"grid_row",""); set(row,"grid_column",""); };
    let dragged;
    const images = new WeakMap();

    function move(row, target) {
        const list = visible();
        const index = list.indexOf(target);
        if (index < 0 || !list.includes(row) || row === target) return;
        const start = list.indexOf(row);
        const affected = list.slice(Math.min(start,index), Math.max(start,index)+1);
        list.splice(start,1);
        list.splice(index,0,row);
        affected.forEach(unpin);
        list.forEach((item,i) => set(item,"order",i+1));
        render();
    }

    function render() {
        const items = visible();
        const warnings = new Set();
        const used = new Set();
        matrix.replaceChildren();
        const hidden = editor.querySelector(".hidden-videos");
        hidden.replaceChildren();
        rows().filter(row=>!items.includes(row)).forEach(row=>{
            const restore=document.createElement("button");
            restore.type="button";
            restore.textContent="Вернуть · "+(value(row,"title") || value(row,"url").slice(0,55));
            restore.onclick=()=>{field(row,"visible").checked=true;render();};
            hidden.append(restore);
        });
        matrix.style.setProperty("--cols",cols());
        matrix.style.setProperty("--gap",Math.min(48, Math.max(0,+setting("grid_gap").value))+"px");
        matrix.style.setProperty("--mobile",setting("mobile_columns").value);
        items.forEach((row,i) => {
            const tile = document.createElement("div");
            const orientation = value(row,"orientation");
            const w = number(row,"grid_width");
            const h = number(row,"grid_height") || w*(orientation === "portrait" ? 3 : 1);
            const x = number(row,"grid_column"), y = number(row,"grid_row");
            tile.className = "video-tile " + orientation;
            tile.style.setProperty("--w",Math.min(w,cols()));
            tile.style.setProperty("--h",h);
            if (!!x !== !!y) warnings.add("Введите обе координаты.");
            if ((x || 1)+w-1 > cols()) warnings.add("Плитка выходит за границу сетки.");
            if (x>0 && y>0 && y<=50 && x+w-1<=cols()) {
                tile.style.setProperty("--x",x);
                tile.style.setProperty("--y",y);
                for (let a=x;a<x+w;a++) for (let b=y;b<y+h;b++) {
                    const cell = a+","+b;
                    if (used.has(cell)) warnings.add("Закреплённые плитки пересекаются.");
                    used.add(cell);
                }
            }
            const picture = images.get(row) || (!field(row,"preview-clear")?.checked &&
                row.querySelector(".file-upload a")?.href);
            if (picture) {
                const img = document.createElement("img");
                img.src = picture;
                img.alt = "";
                img.draggable = false;
                tile.append(img);
            }
            const label = document.createElement("strong");
            label.textContent = (i+1)+". "+(value(row,"title") || "Видео "+(field(row,"id")?.value || (i+1)))+
                (x && y ? " · закреплено" : "");
            label.title = value(row,"url");
            const tools = document.createElement("div");
            tools.className = "tools";
            function button(text,title,fn,disabled=false) {
                const b=document.createElement("button");
                b.type="button";
                b.textContent=text;
                b.title=title;
                b.setAttribute("aria-label",title);
                b.disabled=disabled;
                b.onclick=fn;
                tools.append(b);
            }
            button("←","Раньше",()=>move(row,items[i-1]),!i);
            button("→","Позже",()=>move(row,items[i+1]),i===items.length-1);
            button("−","Уже",()=>{set(row,"grid_width",w-1);render();},w<=1);
            button("+","Шире",()=>{set(row,"grid_width",w+1);render();},(x||1)+w>cols());
            button("Правка","Настроить видео",()=>{row.scrollIntoView({block:"center"});field(row,"title").focus({preventScroll:true});});
            button("×","Скрыть из сетки",()=>{field(row,"visible").checked=false;render();});
            tile.append(label,tools);
            tile.draggable=true;
            tile.ondragstart=e=>{dragged=row;e.dataTransfer.setData("text/plain",row.id);};
            tile.ondragover=e=>{if(dragged){e.preventDefault();tile.classList.add("target");}};
            tile.ondragleave=()=>tile.classList.remove("target");
            tile.ondrop=e=>{e.preventDefault();tile.classList.remove("target");move(dragged,row);dragged=null;};
            tile.ondragend=()=>{dragged=null;};
            matrix.append(tile);
        });
        status.className=warnings.size ? "warning" : "";
        status.textContent = (!enabled.checked ? "Сетка выключена. " : "") +
            "В сетке " + items.length + " из " + rows().length + ". " +
            [...warnings].join(" ") + (layout.classList.contains("phone") ?
            " На телефоне используется порядок и формат видео." : "");
    }

    editor.querySelectorAll("[data-view]").forEach(b=>b.onclick=()=>{
        layout.classList.toggle("phone",b.dataset.view==="phone");
        editor.querySelectorAll("[data-view]").forEach(t=>t.setAttribute("aria-pressed",t===b));
        render();
    });
    editor.querySelectorAll("[data-layout]").forEach(b=>b.onclick=()=>{
        visible().forEach((row,i)=>{
            unpin(row);
            if (b.dataset.layout==="auto") return;
            set(row,"grid_width",b.dataset.layout==="lead" && !i ? Math.min(2,cols()) : 1);
            set(row,"grid_height",0);
        });
        render();
    });
    group.closest("form").addEventListener("input",e=>{
        if (group.contains(e.target) || e.target===enabled || e.target.id.includes("grid_") ||
            e.target===setting("mobile_columns")) render();
    });
    group.addEventListener("change",e=>{
        if (e.target.type==="file") {
            const row=e.target.closest(".inline-related");
            if (images.has(row)) URL.revokeObjectURL(images.get(row));
            images.delete(row);
            if (e.target.files[0]) images.set(row,URL.createObjectURL(e.target.files[0]));
        }
        render();
    });
    document.addEventListener("formset:removed",()=>setTimeout(render,0));
    function addLinks() {
        group.querySelectorAll(".inline-related:not(.empty-form) h3").forEach(header=>{
            if (header.querySelector(".preview-link")) return;
            const a=document.createElement("a");
            a.className="preview-link";
            a.href="#grid-editor";
            a.textContent="↑ К сетке";
            header.append(" ",a);
        });
    }
    document.addEventListener("formset:added",()=>{addLinks();render();});
    addLinks();
    render();
});
