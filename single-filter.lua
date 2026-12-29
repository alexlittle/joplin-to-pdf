-- Pandoc filter for generate-single.py

-- Tables too wide for the page get relative column widths, so their text wraps.
-- Widths follow the longest cell in each table column.
local MAX_CHARS = 60 -- roughly what fits across an A5 page

local function fit_to_page(tbl)
  local longest = {}
  local function measure(rows)
    for _, row in ipairs(rows) do
      for i, cell in ipairs(row.cells) do
        local len = utf8.len(pandoc.utils.stringify(cell.contents))
        longest[i] = math.max(longest[i] or 1, len)
      end
    end
  end
  measure(tbl.head.rows)
  for _, body in ipairs(tbl.bodies) do measure(body.body) end

  local total = 0
  for _, len in ipairs(longest) do total = total + len end
  if total <= MAX_CHARS then return end

  -- cap very long cells so they don't squeeze the other columns
  local weight, sum = {}, 0
  for i, len in ipairs(longest) do
    weight[i] = math.min(math.max(len, 8), 40)
    sum = sum + weight[i]
  end
  local specs = tbl.colspecs
  for i = 1, #specs do specs[i] = { specs[i][1], weight[i] / sum } end
  tbl.colspecs = specs
end

-- Arabic needs its own font and right-to-left setting.
-- U+0600-U+06FF are the UTF-8 sequences starting with bytes 0xD8-0xDB.
local function is_arabic(el)
  return el and el.t == "Str" and el.text:find("[\216-\219]") ~= nil
end

-- Wrap each run of Arabic words (and the spaces between them) in one \textarabic
function Inlines(inlines)
  local out, i = pandoc.List(), 1
  while i <= #inlines do
    if is_arabic(inlines[i]) then
      local words = inlines[i].text
      while inlines[i + 1] and inlines[i + 1].t == "Space" and is_arabic(inlines[i + 2]) do
        words = words .. " " .. inlines[i + 2].text
        i = i + 2
      end
      out:insert(pandoc.RawInline("latex", "\\textarabic{" .. words .. "}"))
    else
      out:insert(inlines[i])
    end
    i = i + 1
  end
  return out
end

-- Start a new page first if a short table (with any heading and intro just
-- before it) wouldn't otherwise fit on this one
local function keep_tables_together(blocks)
  local i = 1
  while i <= #blocks do
    if blocks[i].t == "Table" then
      local rows = #blocks[i].head.rows
      for _, body in ipairs(blocks[i].bodies) do rows = rows + #body.body end

      -- walk back over the intro paragraphs to the heading, and any headings above it
      local start, lines, seen_header = i, rows + 4, false
      for j = i - 1, math.max(i - 6, 1), -1 do
        local t = blocks[j].t
        if t == "Header" then
          start, lines, seen_header = j, lines + 3, true
        elseif t ~= "RawBlock" and (t ~= "Para" or seen_header) then
          break
        end
      end

      if rows <= 25 then
        blocks:insert(start, pandoc.RawBlock("latex", "\\needspace{" .. lines .. "\\baselineskip}"))
        i = i + 1
      end
    end
    i = i + 1
  end
  return blocks
end

function Pandoc(doc)
  doc.blocks = keep_tables_together(doc.blocks)
  return doc
end

return {
  { Inlines = Inlines },
  { Table = function(tbl) fit_to_page(tbl) return tbl end },
  { Pandoc = Pandoc },
}
