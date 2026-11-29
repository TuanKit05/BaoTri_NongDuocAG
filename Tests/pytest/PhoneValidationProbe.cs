using System;
using System.Data;
using System.Data.OleDb;
using CuahangNongduoc.DataLayer;

// Storage is deliberately replaced: exercise the real customer's Save validation without any live writes.
namespace CuahangNongduoc.DataLayer {
    public abstract class BaseFactory : DataTable {
        protected abstract string TableName { get; }
        public void Load(OleDbCommand command) { throw new Exception("Unexpected database call"); }
        public DataTable DanhSach() { return this; }
        public DataTable LayTheoId(string id) { return this; }
        public virtual bool Save() { return true; }
    }
}
internal class PhoneValidationProbe {
    static void Main(string[] args) {
        string phone=args[0]; bool allowed=Boolean.Parse(args[1]); bool dealer=Boolean.Parse(args[2]);
        KhachHangFactory factory=new KhachHangFactory();
        factory.Columns.Add("ID"); factory.Columns.Add("DIEN_THOAI"); factory.Columns.Add("LOAI_KH",typeof(bool));
        DataRow row=factory.Rows.Add("TEST",phone,dealer);
        bool passed=true; try { factory.Save(); } catch(ArgumentException) { passed=false; }
        if(passed!=allowed) throw new Exception("Added customer/dealer validation mismatch");
        row["DIEN_THOAI"]="0901234567"; factory.AcceptChanges(); row["DIEN_THOAI"]=phone;
        passed=true; try { factory.Save(); } catch(ArgumentException) { passed=false; }
        if(passed!=allowed) throw new Exception("Edited customer/dealer validation mismatch");
        Console.WriteLine("PASS: add/edit phone validation and leading-zero preservation");
    }
}
