import StatementDetails from '../CSV/StatementDetails'
import PDFTableEditor from './PDFTableEditor'
import { GetStatementDetailsResponse } from '../import_utils'

type Props = {
    data: { message: GetStatementDetailsResponse }
    mutate: () => void
}

const PDFImport = ({ data, mutate }: Props) => {
    return (
        //// Neoffice — on a phone the file is under what was read in it, and the page scrolls as one
        <div className="w-full flex max-md:flex-col">
            <div className="w-[45%] p-4 h-[calc(100vh-72px)] overflow-scroll max-md:h-auto max-md:w-full max-md:overflow-visible">
                <StatementDetails data={data.message} />
            </div>
            <div className="w-[55%] border-s pe-1 ps-0 border-outline-gray-2 h-[calc(100vh-72px)] overflow-scroll max-md:h-auto max-md:w-full max-md:border-s-0">{/* //// Neoffice — max-md: a phone */}
                <PDFTableEditor data={data.message} mutate={mutate} />
            </div>
        </div>
    )
}

export default PDFImport
